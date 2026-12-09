from datetime import datetime
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class WatchEvent(Base):
    __tablename__ = 'watch_events'
    __table_args__ = (CheckConstraint("action IN ('view', 'detail', 'rate', 'like', 'dislike')", name='valid_action'),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.id'))
    action: Mapped[str] = mapped_column(String(10))
    value: Mapped[float | None]  # stars for 'rate'
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kafka_partition: Mapped[int | None]
    kafka_offset: Mapped[int | None] = mapped_column(BigInteger)
