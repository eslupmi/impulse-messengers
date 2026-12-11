from pathlib import Path

import pytest
from jinja2 import Template


PACKAGES = Path(__file__).resolve().parents[1] / "packages"


@pytest.fixture(params=[
    ("slack", ":snowflake:", ":white_check_mark:"),
    ("mattermost", ":snowflake:", ":white_check_mark:"),
    ("telegram", "❄️", "✅"),
    ("pachca", "❄️", "✅"),
], ids=["slack", "mattermost", "telegram", "pachca"])
def alert_body(request):
    messenger, snowflake, resolved_icon = request.param
    path = PACKAGES / f"impulse-{messenger}" / "src" / f"impulse_{messenger}" / "resources" / "body.j2"
    return Template(path.read_text(encoding="utf-8"), autoescape=messenger == "telegram"), snowflake, resolved_icon


def _alert(fingerprint, *, status="firing", **labels):
    return {"fingerprint": fingerprint, "status": status, "labels": labels, "annotations": {}}


def _frozen(alert):
    return {"fingerprint": alert["fingerprint"], "labels": alert["labels"]}


def _render(template, alerts, frozen_alerts=None, *, common_labels=None, incident_status="firing"):
    payload = {"alerts": alerts, "commonLabels": common_labels or {}}
    incident = {"status": incident_status, "assigned_user": "", "assigned_user_id": ""}
    if frozen_alerts is not None:
        incident["frozen_alerts"] = frozen_alerts
    return template.render(payload=payload, incident=incident, parents={}, childs={})


@pytest.mark.parametrize(("labels", "name"), [
    ({"instance": "host-1"}, "host-1"),
    ({"alertname": "HostUnavailable"}, "HostUnavailable"),
    ({}, "abc123"),
])
def test_single_frozen_alert_is_marked_even_without_instance(alert_body, labels, name):
    template, snowflake, _ = alert_body
    alert = _alert("abc123", **labels)

    rendered = _render(template, [alert], [_frozen(alert)], incident_status="resolved")

    assert f"{name} {snowflake}" in rendered


def test_frozen_resolved_alert_retains_resolved_marker_in_list(alert_body):
    template, snowflake, resolved_icon = alert_body
    resolved = _alert("a", status="resolved", instance="host-1")
    firing = _alert("b", instance="host-2")

    rendered = _render(template, [resolved, firing], [_frozen(resolved)])

    assert f"host-1 {resolved_icon} {snowflake}" in rendered
    assert "host-2" in rendered
    assert rendered.count(snowflake) == 1


def test_missing_frozen_alerts_stay_visible_and_return_without_duplicates(alert_body):
    template, snowflake, _ = alert_body
    firing = _alert("a", instance="host-1", zone="east")
    missing = _alert("b", instance="saved-host-2", zone="west")
    also_missing = _alert("c", instance="saved-host-3")
    freezes = [_frozen(missing), _frozen(also_missing)]

    rendered = _render(template, [firing], freezes, common_labels={"zone": "east"})
    assert f"saved-host-2 {snowflake}" in rendered
    assert f"saved-host-3 {snowflake}" in rendered
    assert ("zone=<code>west</code>" if template.environment.autoescape else "zone=`west`") in rendered
    assert rendered.count(snowflake) == 2

    returned = _alert("b", instance="saved-host-2", zone="west")
    returned["annotations"]["value"] = "42"
    rendered = _render(template, [firing, returned], freezes)
    assert f"saved-host-2 {snowflake}" in rendered
    assert rendered.count("saved-host-2") == 1
    assert "value=" in rendered and "42" in rendered
    assert f"saved-host-3 {snowflake}" in rendered
    assert rendered.count(snowflake) == 2


def test_saved_frozen_alerts_keep_provider_escaping(alert_body):
    template, snowflake, _ = alert_body
    firing = _alert("a", instance="host-1")
    missing = _alert("b", instance="host<2>", zone="west&east")

    rendered = _render(template, [firing], [_frozen(missing)])

    if template.environment.autoescape:
        assert f"host&lt;2&gt; {snowflake}" in rendered
        assert "zone=<code>west&amp;east</code>" in rendered
    else:
        assert f"host<2> {snowflake}" in rendered
        assert "zone=`west&east`" in rendered


def test_old_incident_without_frozen_alerts_renders_as_before(alert_body):
    template, snowflake, _ = alert_body

    alerts = [_alert("a", instance="host-1")]
    rendered = _render(template, alerts)

    assert _render(template, alerts, []) == rendered
    assert "Instance:" in rendered
    assert "host-1" in rendered
    assert snowflake not in rendered


def test_empty_payload_renders_a_saved_frozen_alert(alert_body):
    template, snowflake, _ = alert_body
    frozen_alert = _alert("abc123", instance="saved-host", zone="west", team="oncall")

    rendered = _render(template, [], [_frozen(frozen_alert)], common_labels={"zone": "east", "team": "oncall"})

    assert f"saved-host {snowflake}" in rendered
    if template.environment.autoescape:
        assert "zone=<code>west</code>" in rendered
        assert rendered.count("team=<code>oncall</code>") == 1
    else:
        assert "zone=`west`" in rendered
        assert rendered.count("team=`oncall`") == 1


def test_ordinary_common_labels_remain_omitted_from_alert_rows(alert_body):
    template, _, _ = alert_body
    alerts = [_alert("a", instance="host-1", zone="west"), _alert("b", instance="host-2")]

    rendered = _render(template, alerts, common_labels={"zone": "east"})

    assert "host-1" in rendered
    assert "east" in rendered
    assert "west" not in rendered
