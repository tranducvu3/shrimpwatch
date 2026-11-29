from datetime import datetime, timedelta

import pytest

from app.core.clock import utcnow
from app.core.config import settings
from app.domain.models import DeviceType, MetricType
from app.domain.scenarios import ScenarioType
from app.simulator.pond_model import PondSimulator
from app.simulator.runner import BACKFILL_HOURS, backfill_start, tick, warm_up


def test_step_emits_one_record_per_metric():
    records = PondSimulator("pond-01").step(utcnow(), pump_failed=False)
    assert [r.metric for r in records] == [
        MetricType.TEMPERATURE,
        MetricType.DO,
        MetricType.PH,
        MetricType.SALINITY,
        MetricType.ORP,
        MetricType.PUMP_POWER,
        MetricType.PUMP_STATUS,
    ]
    pump = [r for r in records if r.device_type == DeviceType.PUMP]
    assert {r.device_id for r in pump} == {"pump-pond-01"}


def test_simulator_do_and_orp_fall_when_pump_fails():
    sim = PondSimulator("pond-03")
    t = utcnow()
    first = {r.metric.value: r.value for r in sim.step(t, pump_failed=False)}
    for i in range(1, 21):
        last = {r.metric.value: r.value for r in sim.step(t + timedelta(seconds=30 * i), pump_failed=True)}
    assert last["do"] < first["do"] - 0.7, f"DO should fall without aerator: {first['do']} -> {last['do']}"
    assert last["orp"] < first["orp"], "ORP should fall with DO"
    assert last["pump_power"] == 0.0
    assert "salinity" in last


def test_do_and_orp_recover_within_minutes_once_the_aerator_is_repaired():
    sim = PondSimulator("pond-03")
    t = datetime(2026, 1, 1, 12, 0)
    before = _values(sim.step(t, pump_failed=False))
    for i in range(1, 41):  # 20 min without aerator
        failed = _values(sim.step(t + timedelta(seconds=30 * i), pump_failed=True))
    assert failed["do"] < before["do"] - 1.5
    t += timedelta(minutes=20)
    for i in range(1, 11):  # 5 min after the repair
        repaired = _values(sim.step(t + timedelta(seconds=30 * i), pump_failed=False))
    assert repaired["do"] > before["do"] - 0.3, f"DO should be back near normal: {before['do']} -> {repaired['do']}"
    assert repaired["orp"] > before["orp"] - 40


def test_do_is_back_at_its_level_two_minutes_after_a_condition_ends():
    # Same seed and times: `normal` never had the condition, so the comparison does not depend on time of day
    normal, hit = PondSimulator("pond-05"), PondSimulator("pond-05")
    t = datetime(2026, 1, 1, 12, 0)
    for i in range(1, 11):  # 5 min of a condition that pulls DO down
        ts = t + timedelta(seconds=30 * i)
        base = _values(normal.step(ts, pump_failed=False))
        low = _values(hit.step(ts, pump_failed=False, offsets={ScenarioType.DO: -3.0}))
    assert low["do"] < base["do"] - 0.8
    t += timedelta(minutes=5)
    for i in range(1, 5):  # 2 min after it ends
        ts = t + timedelta(seconds=30 * i)
        base = _values(normal.step(ts, pump_failed=False))
        back = _values(hit.step(ts, pump_failed=False))
    # Closer than the "DO falling fast" rule's 0.25 mg/L over 5 minutes: a recovered pond must not read as falling
    assert back["do"] > base["do"] - 0.2


def _values(records):
    return {r.metric.value: r.value for r in records}


def test_offsets_shift_temperature_ph_and_salinity():
    t = utcnow()
    base = _values(PondSimulator("pond-02").step(t, pump_failed=False))
    offsets = {ScenarioType.TEMPERATURE: 4.0, ScenarioType.PH: 0.8, ScenarioType.SALINITY: -7.0}
    shifted = _values(PondSimulator("pond-02").step(t, pump_failed=False, offsets=offsets))
    assert shifted["temperature"] == pytest.approx(base["temperature"] + 4.0, abs=0.01)
    assert shifted["ph"] == pytest.approx(base["ph"] + 0.8, abs=0.01)
    assert shifted["salinity"] == pytest.approx(base["salinity"] - 7.0, abs=0.01)


def test_do_offset_pulls_do_down_while_pump_runs():
    # Same seed, same start time: only the DO offset differs -> the comparison does not depend on time of day
    normal, low = PondSimulator("pond-04"), PondSimulator("pond-04")
    t = utcnow()
    for i in range(61):  # 30 minutes, time constant ~10 minutes
        ts = t + timedelta(seconds=30 * i)
        base = _values(normal.step(ts, pump_failed=False))
        last = _values(low.step(ts, pump_failed=False, offsets={ScenarioType.DO: -3.5}))
    assert last["do"] < base["do"] - 2.8, f"DO should follow lowered baseline: {base['do']} vs {last['do']}"
    assert last["orp"] < base["orp"], "ORP should follow DO"
    assert last["pump_power"] > 1000


@pytest.mark.parametrize("pond_id", [f"pond-0{i}" for i in range(1, 7)])
def test_healthy_pond_ph_swing_stays_below_warning(pond_id):
    # 24h at one reading per 30 s like the simulator: a healthy pond must not trigger the pH swing alert
    sim = PondSimulator(pond_id)
    start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    ph = [
        next(
            r.value for r in sim.step(start + timedelta(seconds=30 * i), pump_failed=False) if r.metric == MetricType.PH
        )
        for i in range(2880)
    ]
    assert max(ph) - min(ph) < settings.PH_SWING_WARN
    assert max(ph) < settings.PH_WARN_HIGH


def test_backfill_start_without_data_covers_full_window():
    now = utcnow()
    assert backfill_start(now, None) == now - timedelta(hours=BACKFILL_HOURS)


def test_backfill_start_only_fills_gap_after_latest_reading():
    now = utcnow()
    latest = now - timedelta(minutes=3)
    assert backfill_start(now, latest) == latest + timedelta(seconds=settings.SIMULATOR_INTERVAL_SEC)


def test_backfill_start_caps_at_window_for_old_data():
    now = utcnow()
    assert backfill_start(now, now - timedelta(days=2)) == now - timedelta(hours=BACKFILL_HOURS)


def test_warm_up_sends_only_gap_but_warms_model_state():
    now = utcnow()
    warmed = {"pond-01": PondSimulator("pond-01", seed=0)}
    records = warm_up(warmed, now, send_from=now - timedelta(minutes=2))
    # Send only the last ~2 minutes (5 steps x number of metrics), not the whole 6h again
    assert 0 < len(records) <= 5 * len(PondSimulator("pond-01").step(now, pump_failed=False))
    assert all(datetime.fromisoformat(r["timestamp"]) >= now - timedelta(minutes=2) for r in records)

    # The model has run through the 6h, so the next step continues the old series (no jump back to the initial DO)
    cold = PondSimulator("pond-01", seed=0)
    warm_up({"pond-01": cold}, now, send_from=None)
    assert cold._do_last == warmed["pond-01"]._do_last
    assert cold._do_last_ts == now


class _FakeClient:
    def __init__(self, states, faults=()):
        self.states = states
        self.faults = set(faults)
        self.sent = []

    def pond_states(self):
        return self.states

    def active_system_faults(self):
        return self.faults

    def ingest_batch(self, batch):
        self.sent.extend(batch)

        class _Resp:
            status_code = 202

        return _Resp()


def test_offline_probe_sends_only_aerator_readings():
    now = utcnow()
    states = {"pond-01": {"conditions": {"sensor_offline": {"started_at": now}}}, "pond-02": {}}
    client = _FakeClient(states)
    tick(client, {p: PondSimulator(p) for p in states}, now)
    by_pond = {p: {r["device_type"] for r in client.sent if r["pond_id"] == p} for p in states}
    assert by_pond["pond-01"] == {DeviceType.PUMP.value}
    assert by_pond["pond-02"] == {DeviceType.PUMP.value, DeviceType.WATER_NODE.value}


def test_feed_stopped_fault_sends_nothing_but_keeps_the_ponds_going():
    now = utcnow()
    client = _FakeClient({"pond-01": {}}, faults={"feed_stopped"})
    sim = PondSimulator("pond-01")
    tick(client, {"pond-01": sim}, now)
    assert client.sent == []
    assert sim._do_last_ts == now  # the model still stepped, so DO continues when the feed is back
