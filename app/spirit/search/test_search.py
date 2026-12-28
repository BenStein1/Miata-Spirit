"""Build and exercise the shared lookup on synthetic, disposable indexes."""
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    binary = root / "search"
    subprocess.run(["c++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                    Path(__file__).with_name("search.cpp"), "-lsqlite3", "-o", binary],
                   check=True)
    folder = root / "addr"
    folder.mkdir()

    def search(query, *origin, error=False):
        proc = subprocess.run([binary, root, *origin], input=query + "\n",
                              text=True, capture_output=True, timeout=5)
        assert proc.returncode == int(error), (query, proc)
        assert bool(proc.stderr) == error, proc
        return proc.stdout.splitlines()

    assert not search("42 lant", error=True)
    assert not list(folder.iterdir())
    index = folder / "NA2.db"
    with closing(sqlite3.connect(index)) as db:
        db.executescript("""
            PRAGMA user_version=1;
            CREATE TABLE addresses(number TEXT, street TEXT, city TEXT, region TEXT,
                postcode TEXT, lat REAL, lon REAL, street_key TEXT, city_key TEXT, country TEXT);
            CREATE INDEX by_number ON addresses(number,street_key);
            INSERT INTO addresses VALUES
            ('42','East Lantern Way','Cedarbay','CA','99001',37,-121,'E LANTERN WAY','CEDARBAY','US'),
            ('42','West Lantern Way','Cedarbay','CA','99001',37,-122,'W LANTERN WAY','CEDARBAY','US'),
            ('42','West Lantern Way','Pineport','CA','99002',38,-123,'W LANTERN WAY','PINEPORT','US');
        """)
    original = index.read_bytes()
    east = "42 East Lantern Way, Cedarbay, CA 99001\t37.0\t-121.0"
    west = "42 West Lantern Way, Cedarbay, CA 99001\t37.0\t-122.0"
    other = "42 West Lantern Way, Pineport, CA 99002\t38.0\t-123.0"
    assert set(search("42 lant")) == {east, west, other}
    assert search("42 west lant", "38", "-123") == [other, west]
    assert set(search("42 w lant")) == {west, other}
    assert search("42 West Lantern Way, Cedarbay CA") == [west]
    assert not search("42 E Lantern 99002")
    assert not search("52 Lantern")
    assert not search("42 Lantern", "91", "-123", error=True)
    assert not search("42 Lantern\0invalid", error=True)
    assert not search("a" * 129, error=True)
    assert search("37.0, -121.0") == ["Coordinates, 37.0  -121.0\t37.0\t-121.0"]
    assert index.read_bytes() == original
    with closing(sqlite3.connect(index)) as db:
        db.execute("PRAGMA user_version=2")
    assert not search("42 lant", error=True)
    with closing(sqlite3.connect(folder / "POI.db")) as db:
        db.executescript("""
            PRAGMA user_version=1;
            CREATE TABLE pois(name,category,street,city,lat,lon,name_key);
            CREATE INDEX by_name ON pois(name_key);
            INSERT INTO pois VALUES ('Lanterndome','park','','Pineport',38,-123,'LANTERNDOME');
        """)
    assert search("lanternd") == ["Lanterndome, park · Pineport\t38\t-123"]
    print("Offline search checks passed")
