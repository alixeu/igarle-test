"""Offline single-ETF execution and operations reference. Integer cents and shares."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import sqlite3


@contextmanager
def transaction(path):
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


class GateClosed(RuntimeError):
    pass


class NeverSent(GateClosed):
    """The egress adapter has definitely rejected this specific call before transmission."""


@dataclass(frozen=True)
class Order:
    key: str
    side: str
    quantity: int
    limit: int
    fee_per_share: int = 0

    def __post_init__(self):
        if (not self.key or self.side not in ("buy", "sell")
                or any(type(v) is not int for v in (self.quantity, self.limit, self.fee_per_share))
                or min(self.quantity, self.limit) <= 0 or not 0 <= self.fee_per_share < self.limit):
            raise ValueError("Invalid whole-share limit order")


@dataclass(frozen=True)
class Admission:
    now: int
    clock_error: int
    quote_at: int
    quote_received: int
    deadline: int
    authorization_end: int
    open_market: bool = True
    evidence_rejection: str | None = None

    def rejection(self):
        lower, upper = self.now - self.clock_error, self.now + self.clock_error
        if self.clock_error < 0:
            return "clock"
        if not self.open_market:
            return "market_closed"
        if upper >= min(self.deadline, self.authorization_end):
            return "expired"
        if not self.quote_at <= self.quote_received <= lower or upper - self.quote_at > 5:
            return "quote"
        return self.evidence_rejection


@dataclass(frozen=True)
class Fill:
    identity: str
    key: str
    quantity: int
    price: int
    fee: int


@dataclass(frozen=True)
class Snapshot:
    """One consistent broker read. Order, execution and account parts may be incomplete."""

    water: int
    orders: tuple
    fills: tuple
    cash: int
    shares: int


def balance(opening, orders, fills):
    cash, shares = opening, 0
    for fill in fills:
        direction = 1 if orders[fill.key].side == "buy" else -1
        cash -= direction * fill.quantity * fill.price + fill.fee
        shares += direction * fill.quantity
    return cash, shares


class SimBroker:
    """Independent durable simulator. Its fence models control over a real egress path."""

    def __init__(self, path, opening=100_000):
        self.path, self.opening = path, opening
        with transaction(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS control(epoch INTEGER, stopped INTEGER, water INTEGER)")
            db.execute("INSERT INTO control SELECT 1, 0, 0 WHERE NOT EXISTS (SELECT 1 FROM control)")
            db.execute("CREATE TABLE IF NOT EXISTS submitted (key TEXT PRIMARY KEY, body TEXT, status TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS fills (id TEXT PRIMARY KEY, body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS traffic (key TEXT)")

    def fence(self, stopped):
        with transaction(self.path) as db:
            db.execute("UPDATE control SET epoch=epoch+1, stopped=?", (int(stopped),))
            return db.execute("SELECT epoch FROM control").fetchone()[0]

    def send(self, order, epoch, admission):
        with transaction(self.path) as db:
            authorized, stopped = db.execute("SELECT epoch, stopped FROM control").fetchone()
            if stopped or authorized != epoch or admission().rejection():
                raise NeverSent("Egress fence or sending deadline")
            # Deliberately count every request, even one reusing an accepted ID.
            db.execute("INSERT INTO traffic VALUES (?)", (order.key,))
            db.execute("INSERT OR IGNORE INTO submitted VALUES (?, ?, 'open')",
                       (order.key, json.dumps(asdict(order))))
            db.execute("UPDATE control SET water=water+1")

    def change(self, key, status, fills=()):
        with transaction(self.path) as db:
            updated = db.execute("UPDATE submitted SET status=? WHERE key=?", (status, key))
            if updated.rowcount != 1:
                raise KeyError(key)
            for fill in fills:
                db.execute("INSERT INTO fills VALUES (?, ?)", (fill.identity, json.dumps(asdict(fill))))
            db.execute("UPDATE control SET water=water+1")

    def snapshot(self):
        with transaction(self.path) as db:
            submitted = [(Order(**json.loads(row["body"])), row["status"])
                         for row in db.execute("SELECT body,status FROM submitted")]
            fills = tuple(Fill(**json.loads(row[0])) for row in db.execute("SELECT body FROM fills"))
            totals = {}
            for fill in fills:
                totals[fill.key] = totals.get(fill.key, 0) + fill.quantity
            cash, shares = balance(self.opening, {order.key: order for order, _ in submitted}, fills)
            water = db.execute("SELECT water FROM control").fetchone()[0]
            return Snapshot(water, tuple((o.key, s, totals.get(o.key, 0)) for o, s in submitted),
                            fills, cash, shares)

    def traffic(self):
        with transaction(self.path) as db:
            return [row[0] for row in db.execute("SELECT key FROM traffic ORDER BY rowid")]


class Ledger:
    """Reserve, claim once, and reconcile a single account at a common broker waterline."""

    def __init__(self, path, opening=100_000):
        self.path, self.opening = path, opening
        with transaction(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS orders (key TEXT PRIMARY KEY, body TEXT, state TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS fills (id TEXT PRIMARY KEY, body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS cursor (water INTEGER, blocked INTEGER)")
            db.execute("INSERT INTO cursor SELECT -1, 1 WHERE NOT EXISTS (SELECT 1 FROM cursor)")
            db.execute("CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY, body TEXT, head TEXT)")

    @staticmethod
    def _audit(db, event, **fields):
        prior = db.execute("SELECT seq,head FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        seq, head = (prior[0] + 1, prior[1]) if prior else (1, "0" * 64)
        body = json.dumps([seq, event, fields], sort_keys=True, separators=(",", ":"))
        db.execute("INSERT INTO audit VALUES (?, ?, ?)", (seq, body, chain_hash(head, body)))

    def _account(self, db):
        orders = {row["key"]: (Order(**json.loads(row["body"])), row["state"])
                  for row in db.execute("SELECT key,body,state FROM orders")}
        fills = tuple(Fill(**json.loads(row[0])) for row in db.execute("SELECT body FROM fills"))
        cash, shares = balance(self.opening, {key: entry[0] for key, entry in orders.items()}, fills)
        totals = {key: 0 for key in orders}
        for fill in fills:
            totals[fill.key] += fill.quantity
        cash_held, shares_held = 0, 0
        for key, (order, state) in orders.items():
            if state in ("reserved", "possibly_sent"):
                left = order.quantity - totals[key]
                if order.side == "buy":
                    cash_held += left * (order.limit + order.fee_per_share)
                else:
                    shares_held += left
        return orders, fills, (cash, shares, cash_held, shares_held)

    def report(self):
        with transaction(self.path) as db:
            orders, _, amounts = self._account(db)
            water, blocked = db.execute("SELECT water,blocked FROM cursor").fetchone()
            return dict(zip(("cash", "shares", "cash_held", "shares_held"), amounts), water=water,
                        blocked=bool(blocked), states={key: state for key, (_, state) in orders.items()})

    def _mark_unsent(self, key):
        with transaction(self.path) as db:
            # Proven local rejection releases only this order, not unrelated account discrepancies.
            db.execute("UPDATE orders SET state='not_sent' WHERE key=?", (key,))
            self._audit(db, "egress_proved_unsent", key=key)

    def reserve(self, order):
        body = json.dumps(asdict(order))
        with transaction(self.path) as db:
            orders, _, (cash, shares, cash_held, shares_held) = self._account(db)
            if order.key in orders:
                if orders[order.key][0] != order:
                    raise GateClosed("Same ID with a different order")
                return False
            blocked = db.execute("SELECT blocked FROM cursor").fetchone()[0]
            if blocked or (order.side == "buy" and order.quantity * (order.limit + order.fee_per_share) > cash - cash_held):
                return False
            if order.side == "sell" and order.quantity > shares - shares_held:
                return False
            db.execute("INSERT INTO orders VALUES (?, ?, 'reserved')", (order.key, body))
            self._audit(db, "reserved", order=asdict(order))
            return True

    def send_once(self, key, broker, epoch, admission, crash=lambda _: None):
        reason = admission().rejection()
        with transaction(self.path) as db:
            order = db.execute("SELECT body,state FROM orders WHERE key=?", (key,)).fetchone()
            if order is None or order["state"] != "reserved":
                return False
            if reason:
                if reason == "expired":
                    db.execute("UPDATE orders SET state='expired' WHERE key=?", (key,))
                self._audit(db, "send_rejected", key=key, reason=reason)
                return False
            if db.execute("SELECT blocked FROM cursor").fetchone()[0]:
                return False
            db.execute("UPDATE orders SET state='possibly_sent' WHERE key=?", (key,))
            db.execute("UPDATE cursor SET blocked=1")
            self._audit(db, "possibly_sent", key=key, epoch=epoch)
        crash("before_egress")
        try:
            broker.send(Order(**json.loads(order["body"])), epoch, admission)
        except NeverSent:
            self._mark_unsent(key)
            raise
        crash("after_egress")
        return True

    def reconcile(self, snapshot):
        with transaction(self.path) as db:
            orders, prior_fills, _ = self._account(db)
            prior_water = db.execute("SELECT water FROM cursor").fetchone()[0]
            if snapshot.water < prior_water:
                db.execute("UPDATE cursor SET blocked=1")
                self._audit(db, "stale_snapshot", water=snapshot.water, expected_at_least=prior_water)
                return False
            facts = {fill.identity: fill for fill in prior_fills}
            observed = {key: (status, total) for key, status, total in snapshot.orders}
            tracked = {key for key, (_, state) in orders.items() if state in ("possibly_sent", "closed")}
            clean = set(observed) == tracked and len(snapshot.orders) == len(observed)
            totals = {key: 0 for key in orders}
            for fill in facts.values():
                totals[fill.key] += fill.quantity
            for fill in snapshot.fills:
                if fill.identity in facts:
                    clean &= facts[fill.identity] == fill
                    continue
                if fill.key not in tracked:
                    clean = False
                    continue
                order = orders[fill.key][0]
                within_limit = fill.price <= order.limit if order.side == "buy" else fill.price >= order.limit
                if not (fill.identity and 0 < fill.quantity <= order.quantity - totals[fill.key]
                        and fill.price > 0 and within_limit and 0 <= fill.fee <= fill.quantity * order.fee_per_share):
                    clean = False
                    continue
                db.execute("INSERT INTO fills VALUES (?, ?)", (fill.identity, json.dumps(asdict(fill))))
                self._audit(db, "fill", **asdict(fill))
                facts[fill.identity] = fill
                totals[fill.key] += fill.quantity
            cash, shares = balance(self.opening, {k: o for k, (o, _) in orders.items()}, facts.values())
            clean &= (cash, shares) == (snapshot.cash, snapshot.shares) and min(cash, shares) >= 0
            clean &= all(observed[key][1] == totals[key] for key in observed.keys() & tracked)
            terminal = {"filled", "canceled", "rejected", "expired"}
            clean &= all(status in terminal and (status != "filled" or total == orders[key][0].quantity)
                         for key, (status, total) in observed.items() if key in tracked)
            if clean:
                for key in tracked:
                    if orders[key][1] == "possibly_sent":
                        db.execute("UPDATE orders SET state='closed' WHERE key=?", (key,))
                        self._audit(db, "closed", key=key, water=snapshot.water)
            db.execute("UPDATE cursor SET water=?, blocked=?", (snapshot.water, int(not clean)))
            self._audit(db, "reconciled" if clean else "pending", water=snapshot.water,
                        cash=cash, shares=shares)
            return clean

    def audit(self):
        with transaction(self.path) as db:
            return [tuple(row) for row in db.execute("SELECT seq,body,head FROM audit ORDER BY seq")]


def chain_hash(prior, body):
    return hashlib.sha256(bytes.fromhex(prior) + body.encode()).hexdigest()


def verify_prefix(events, anchor):
    """The caller obtains the anchor separately from the operator restoring this database."""
    anchored_seq, anchored_head = anchor
    if not 1 <= anchored_seq <= len(events):
        return False
    prior = "0" * 64
    for index, (seq, body, head) in enumerate(events, 1):
        if seq != index or chain_hash(prior, body) != head:
            return False
        if seq == anchored_seq and head != anchored_head:
            return False
        prior = head
    return True


def replay_account(events, anchor, opening=100_000):
    """Deterministically recover the recorded order, position and cash decisions."""
    if not verify_prefix(events, anchor):
        raise GateClosed("Audit prefix cannot be established")
    orders, states, executions = {}, {}, {}
    water, blocked = -1, True
    for seq, payload, _ in events:
        event_seq, event, fields = json.loads(payload)
        if seq != event_seq:
            raise GateClosed("Inconsistent audit sequence")
        if event == "reserved":
            order = Order(**fields["order"])
            orders[order.key] = order
            states[order.key] = "reserved"
        elif event in ("possibly_sent", "closed"):
            states[fields["key"]] = event
            if event == "possibly_sent":
                blocked = True
        elif event == "send_rejected" and fields["reason"] == "expired":
            states[fields["key"]] = "expired"
        elif event == "egress_proved_unsent":
            states[fields["key"]] = "not_sent"
        elif event == "fill":
            fill = Fill(**fields)
            executions[fill.identity] = fill
        elif event in ("pending", "reconciled"):
            water, blocked = fields["water"], event == "pending"
        elif event == "stale_snapshot":
            blocked = True
    cash, shares = balance(opening, orders, executions.values())
    totals = {key: 0 for key in orders}
    for fill in executions.values():
        totals[fill.key] += fill.quantity
    unsettled = [(o, o.quantity - totals[k]) for k, o in orders.items()
                 if states[k] in ("reserved", "possibly_sent")]
    return {"cash": cash, "shares": shares, "water": water, "blocked": blocked, "states": states,
            "cash_held": sum(n * (o.limit + o.fee_per_share) for o, n in unsettled if o.side == "buy"),
            "shares_held": sum(n for o, n in unsettled if o.side == "sell")}


@dataclass(frozen=True)
class Health:
    now: int
    next_audit: int
    last_independent_pulse: int
    exit_authorized_until: int
    stock_exposure: int
    pending_since: int | None = None
    market_open: bool = True
    quote_good: bool = True
    journal_good: bool = True
    research_semantics_good: bool = True

    def restrictions(self, heartbeat_seconds, maximum_unknown_seconds):
        exposed = self.stock_exposure > 0 or self.pending_since is not None
        reasons = []
        if self.now - self.last_independent_pulse > heartbeat_seconds:
            reasons.append("heartbeat")
        if not self.journal_good:
            reasons.append("audit")
        if self.market_open and not self.quote_good:
            reasons.append("quote")
        if self.pending_since is not None:
            since = self.now - self.pending_since
            reasons.append("unknown_requires_owner" if since >= maximum_unknown_seconds else "pending")
        if exposed and self.exit_authorized_until <= self.next_audit:
            reasons.append("authorization_gap")
        if not self.research_semantics_good:
            reasons.append("research_isolated")
        return tuple(reasons)


def operations_allow(reasons, *, independent_exit=False):
    return not (set(reasons) - ({"research_isolated"} if independent_exit else set()))
