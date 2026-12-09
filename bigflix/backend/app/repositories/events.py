from app.models.events import WatchEvent


def save(session, user_id, movie_id, action, ts, value=None):
    row = WatchEvent(user_id=user_id, movie_id=movie_id, action=action, ts=ts, value=value)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def delivery(session, row, partition, offset):
    row.kafka_partition = partition
    row.kafka_offset = offset
    session.commit()
