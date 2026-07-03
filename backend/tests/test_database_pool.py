from app.config import Settings
from app.database import DB_POOL_RECYCLE_SECONDS, _invalidate_dead_connections


def test_default_pool_recycle_is_aggressive_for_toolsdb():
    assert Settings().db_pool_recycle_seconds == 180
    assert DB_POOL_RECYCLE_SECONDS == 180


def test_invalidate_dead_connections_marks_stale_transport_as_disconnect():
    class FakeConnection:
        invalidated = False

        def invalidate(self) -> None:
            self.invalidated = True

    connection = FakeConnection()
    context = type(
        "Ctx",
        (),
        {
            "is_disconnect": False,
            "original_exception": RuntimeError(
                "unable to perform operation on <TCPTransport closed=True reading=False>; "
                "the handler is closed"
            ),
            "connection": connection,
        },
    )()
    _invalidate_dead_connections(context)
    assert connection.invalidated