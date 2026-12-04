import time

import pytest

from riftpanel.core.application.services.metron_service import METRON, MetronService, MissingTokenError
from riftpanel.core.domain.exceptions import RiftPanelError
from riftpanel.core.domain.metron import candidates, credits_of, issue_facts
from riftpanel.core.domain.network import ServiceUnavailableError

ISSUE = {
    "id": 31660, "number": "1", "cover_date": "1963-03-01",
    "series": {"id": 5, "name": "The Amazing Spider-Man", "volume": 1, "year_began": 1963},
    "publisher": {"id": 1, "name": "Marvel"}, "desc": "  Spidey's  first\nissue. ", "name": ["Spider-Man", 7],
    "credits": [
        {"id": 1, "creator": "Stan Lee", "role": [{"id": 1, "name": "Writer"}, {"id": 9, "name": "Editor"}]},
        {"id": 2, "creator": "Steve Ditko", "role": [{"id": 2, "name": "Penciller"}, {"id": 3, "name": "Inker"}]},
        {"id": 3, "creator": "Mystery", "role": [{"id": 4, "name": "Hat Maker"}]},
        {"id": 4, "creator": "Stan Lee", "role": [{"id": 5, "name": "Plot"}]},
        "junk", {"creator": None, "role": "x"},
    ],
    "resource_url": "https://metron.cloud/issue/the-amazing-spider-man-1963-1/", "image": "https://x/cover.jpg",
}


def test_reading_an_issue():
    facts = issue_facts(ISSUE)
    assert facts.title == "The Amazing Spider-Man #1" and facts.publisher == "Marvel"
    assert facts.description == "Spidey's first issue." and facts.stories == ("Spider-Man", "7")
    assert facts.credits == (("Writer", ("Stan Lee",)), ("Pencils", ("Steve Ditko",)), ("Inks", ("Steve Ditko",)),
                             ("Editor", ("Stan Lee",)))
    assert facts.link.startswith("https://metron.cloud/")
    assert issue_facts({**ISSUE, "resource_url": "https://evil.example/"}).link == ""
    assert issue_facts({"id": 1}) is None and issue_facts([]) is None and issue_facts({**ISSUE, "number": ""}) is None


def test_reading_a_list():
    rows = {"results": [
        {"id": 1, "number": "1", "cover_date": "1963-03-01", "series": {"name": "Amazing", "volume": 1, "year_began": 1963}},
        {"id": 2, "number": "1", "series": {"name": "Amazing", "volume": 2, "year_began": 1999}},
        {"id": True, "number": "1", "series": {"name": "Bad id"}}, {"id": 3, "series": "flat"}, 7,
    ]}
    found = candidates(rows)
    assert [c.label for c in found] == ["Amazing (1963) #1", "Amazing vol. 2 (1999) #1"]
    assert candidates(None) == [] and candidates({"results": "x"}) == []
    assert credits_of("nope") == ()


class FakeInternet:
    def __init__(self, error=None, headers=None):
        self.asked, self.error, self.held = [], error, []
        self.headers = headers or {}

    def json_with_headers(self, service, url, cancelled=None, headers=None):
        assert service is METRON
        self.asked.append((url, dict(headers or {})))
        if self.error:
            raise self.error
        if "/issue/31660/" in url:
            return ISSUE, self.headers
        return {"results": [{"id": 31660, "number": "1", "series": {"name": "Amazing", "volume": 1, "year_began": 1963}}]}, self.headers

    def hold(self, service, seconds):
        self.held.append(round(seconds))


def metron(tmp_path, internet, token="t0ken"):
    return MetronService(internet, lambda: token, tmp_path / "metron")


def test_search_and_details(tmp_path):
    internet = FakeInternet()
    service = metron(tmp_path, internet)
    found = service.search("  The Amazing   Spider-Man ", "1", "1963")
    assert [c.id for c in found] == [31660]
    url, headers = internet.asked[0]
    assert url == "https://metron.cloud/api/issue/?series_name=The+Amazing+Spider-Man&number=1&cover_year=1963"
    assert headers == {"Authorization": "Bearer t0ken"}
    service.search("The Amazing Spider-Man", "1", "1963")
    assert len(internet.asked) == 1  # remembered for a week
    assert service.issue(31660).title == "The Amazing Spider-Man #1"
    assert metron(tmp_path, internet).search("x", "", "19") is not None
    assert "cover_year" not in internet.asked[-1][0]
    with pytest.raises(RiftPanelError):
        service.search("   ", "1")


def test_without_a_token_nothing_is_sent(tmp_path):
    internet = FakeInternet()
    with pytest.raises(MissingTokenError):
        metron(tmp_path, internet, token=None).search("Amazing", "1")
    assert internet.asked == []


def test_a_refused_token(tmp_path):
    internet = FakeInternet(ServiceUnavailableError("no", 401))
    with pytest.raises(ServiceUnavailableError, match="did not accept your token"):
        metron(tmp_path, internet).check("bad")
    daily = FakeInternet(ServiceUnavailableError("busy", 429, 50_000))
    with pytest.raises(ServiceUnavailableError, match="daily limit"):
        metron(tmp_path, daily).search("Amazing", "1")


def test_limits_are_respected(tmp_path):
    reset = time.time() + 40
    internet = FakeInternet(headers={"x-ratelimit-burst-remaining": "0", "x-ratelimit-burst-reset": str(reset)})
    metron(tmp_path, internet).search("Amazing", "1")
    assert internet.held and 35 <= internet.held[0] <= 41


def test_new_releases(tmp_path):
    from riftpanel.core.application.services.metron_service import COVERS
    from riftpanel.core.domain.metron import releases

    rows = {"results": [
        {"id": 1, "number": "5", "issue": "X", "store_date": "2026-12-01", "image": "https://static.metron.cloud/a.jpg",
         "series": {"name": "Older"}},
        {"id": 2, "number": "1", "store_date": "2026-12-09", "image": "http://insecure/b.jpg", "series": {"name": "Newer"}},
        {"id": 0, "number": "1", "series": {"name": "Bad"}},
    ]}
    found = releases(rows)
    assert [r.title for r in found] == ["Older #5", "Newer #1"] and found[1].image == ""

    class Net(FakeInternet):
        def json_with_headers(self, service, url, cancelled=None, headers=None):
            self.asked.append((url, dict(headers or {})))
            return rows, {}

        def picture(self, service, url, cancelled=None):
            self.asked.append((url, service))
            return b"img"

    internet = Net()
    service = MetronService(internet, lambda: "t0ken", tmp_path / "m", clock=lambda: 1796380800.0)  # 2026-12-04
    newest = service.new_releases("Marvel")
    assert [r.id for r in newest] == [2, 1]  # newest first
    url = internet.asked[0][0]
    assert "publisher_name=Marvel" in url and "store_date_range_after=2026-11-13" in url and "store_date_range_before=2026-12-11" in url
    assert service.cover("https://static.metron.cloud/a.jpg") == b"img"
    assert internet.asked[-1] == ("https://static.metron.cloud/a.jpg", COVERS)  # no token goes with pictures
