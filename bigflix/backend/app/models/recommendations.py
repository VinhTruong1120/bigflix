from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class UserRecommendation(Base):
    __tablename__ = 'user_recommendations'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    movie_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    top_genres: Mapped[list] = mapped_column(JSONB)
    source_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
