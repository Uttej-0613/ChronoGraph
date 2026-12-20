from unittest.mock import MagicMock
from datetime import datetime, timezone
from app.graph_connection import GraphSettings
from app.graph_snapshot import snapshot_payload, publish, query, UPSERT, SELECT
from app.storage import load_records
import pytest

SETTINGS=GraphSettings("bolt://127.0.0.1:7687","neo4j","test-only")
def fixture_driver():
    factory=MagicMock()
    driver=factory.return_value.__enter__.return_value
    session=driver.session.return_value.__enter__.return_value
    tx=MagicMock()
    session.execute_write.side_effect=lambda fn,*args: fn(tx,*args)
    session.execute_read.side_effect=lambda fn,*args: fn(tx,*args)
    return factory,driver,session,tx
def test_deterministic_payload_and_duplicate_rejection():
    records=load_records()
    assert snapshot_payload(records)==snapshot_payload(list(reversed(records)))
    with pytest.raises(ValueError):
        snapshot_payload([records[0],records[0]])
def test_publish_one_transaction_with_fixed_cypher():
    records=load_records()
    factory,driver,session,tx=fixture_driver()
    tx.run.return_value.single.return_value={"published":len(records)}
    result=publish(SETTINGS, records, driver_factory=factory)
    assert result["published"]==len(records)
    assert len(result["snapshot_id"])==64
    sent=tx.run.call_args
    assert sent.args==(UPSERT,)
    assert sent.kwargs["snapshot_id"]==result["snapshot_id"]
    assert sent.kwargs["records"][0]["source_uri"].startswith("synthetic://")
    session.execute_write.assert_called_once()
def test_nonmatching_publication_count_fails():
    factory,_,_,tx=fixture_driver()
    tx.run.return_value.single.return_value={"published":0}
    with pytest.raises(RuntimeError):
        publish(SETTINGS,load_records(), driver_factory=factory)
def test_read_params_not_cypher_interpolation():
    factory,driver,session,tx=fixture_driver()
    query(SETTINGS,"a"*64,start=datetime(2023,3,1,tzinfo=timezone.utc),
          term="a' OR true",driver_factory=factory)
    driver.session.assert_called_once_with(database="neo4j", default_access_mode="READ")
    session.execute_read.assert_called_once()
    assert tx.run.call_args.args==(SELECT,)
    assert tx.run.call_args.kwargs["term"]=="a' OR true"
def test_invalid_query_refuses_before_connect():
    factory=MagicMock()
    with pytest.raises(ValueError):
        query(SETTINGS,"invalid",driver_factory=factory)
    factory.assert_not_called()
