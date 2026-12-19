from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

# SQLite 被多个请求线程共用，必须放开线程检查；其他数据库忽略这项
_connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(config.DATABASE_URL, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def begin_read_snapshot(db: Session) -> None:
    """SQLite 传统模式下 SELECT 不开启事务。让列表、关系和总数使用同一快照。"""
    if db.get_bind().dialect.name == "sqlite":
        conn = db.connection()
        if not conn.connection.driver_connection.in_transaction:
            conn.exec_driver_sql("BEGIN")


def get_for_update(db: Session, model, key: str):
    """作为写事务的首次查询，在判断记录存在前取得锁，持有到提交或回滚。"""
    if db.get_bind().dialect.name == "sqlite":
        # SQLite 忽略 FOR UPDATE，默认延迟事务会让删除插入到检查和写入之间。
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    return db.get(model, key, with_for_update=True)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from . import models  # noqa: F401  建表前必须先把模型注册到 Base.metadata

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
