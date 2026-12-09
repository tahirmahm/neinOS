"""Current-generation fences for a bounded graph of managed Objective observations."""

from datetime import datetime

from store import Store


MAX_OBSERVATIONS = 64


def _inputs(record, replaced=None):
    provenance = record["provenance"]
    inputs = provenance.get("managed_inputs", {})
    grants = provenance.get("maintenance_grants", {})
    if (type(inputs) is not dict or type(grants) is not dict
            or inputs.keys() != grants.keys() or not inputs.keys() <= record["values"].keys()
            or (record.get("managed_sources") and not inputs)):
        raise ValueError("the managed input lineage is incomplete")
    for field, stamp in inputs.items():
        if field == replaced:
            continue
        if not isinstance(stamp, (list, tuple)) or len(stamp) != 3:
            raise ValueError("invalid managed observation")
        owner, revision, port = stamp
        if (type(owner) is not str or not 1 <= len(owner) <= 64
                or type(revision) is not int or revision < 1 or type(port) is not str):
            raise ValueError("invalid managed observation")
        yield owner, revision, port


def capture(db, source_record, target_record, replaced_field):
    """Pin upstream revisions and their oldest timestamp inside the caller's transaction.

    The overwritten target input is irrelevant to the new calculation. Every
    other protected input, and every protected input of a source, is included
    conservatively. One read per distinct source bounds diamonds and repeated ports.
    """
    if not db.in_transaction or replaced_field not in target_record["values"]:
        raise ValueError("observation capture needs a transaction and an existing destination input")
    observations = {}
    records = {source_record["id"]: source_record}
    visiting = {target_record["id"]}
    oldest = None

    def visit(owner, revision, port=None):
        nonlocal oldest
        if owner in visiting:
            raise ValueError("cyclic managed observation lineage")
        if owner not in records:
            if len(records) >= MAX_OBSERVATIONS:
                raise ValueError("managed observation lineage exceeds the supported bound")
            records[owner] = Store._read(db, owner)
        record = records[owner]
        if record["revision"] != revision:
            raise ValueError("a managed ancestor changed after its value was captured")
        if port is not None and port not in record["values"] and port not in record["results"]:
            raise ValueError("unknown source port in managed observation")
        if owner in observations:
            return

        stamp = datetime.fromisoformat(record["updated_at"])
        if stamp.tzinfo is None:
            raise ValueError("managed observation timestamp must carry its time zone")
        observed = stamp.timestamp()
        oldest = observed if oldest is None else min(oldest, observed)
        visiting.add(owner)
        for reference in _inputs(record):
            visit(*reference)
        visiting.remove(owner)
        observations[owner] = revision

    visit(source_record["id"], source_record["revision"])
    for reference in _inputs(target_record, replaced_field):
        visit(*reference)
    if not current(db, observations):
        raise ValueError("an observed source revision is no longer current")
    return observations, oldest


def current(db, observations):
    """Check all captured generations at the managed publication boundary."""
    if not db.in_transaction:
        raise ValueError("observation validation requires an active transaction")
    if type(observations) is not dict or not 1 <= len(observations) <= MAX_OBSERVATIONS:
        return False
    if any(type(owner) is not str or type(revision) is not int or revision < 1
           for owner, revision in observations.items()):
        return False
    placeholders = ",".join("?" for _ in observations)
    rows = db.execute(f"SELECT id,revision FROM objective WHERE id IN ({placeholders})",
                      tuple(observations))
    return dict(rows) == observations
