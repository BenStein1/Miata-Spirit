# Offline destination search

Build from the repository root on Linux with a C++17 compiler and SQLite development headers. Python 3 runs the self-contained test.

```sh
python3 -IB app/spirit/search/test_search.py
c++ -std=c++17 -O2 app/spirit/search/search.cpp -lsqlite3 -o search
printf '%s\n' '42 west lant' | ./search MAP_DIRECTORY
```

Replace `MAP_DIRECTORY` with an existing index directory. The example uses an invented street from the test, which creates and removes its own temporary directory. This source includes no maps or address records outside the test.

The helper reads one line of up to 128 bytes. For a numbered street, city and postal code are optional. A partial street needs at least three letters. Omitting direction allows both east and west. Supply `LAT LON` after the directory to rank address candidates by approximate distance. An unnumbered name searches the optional place index. A decimal latitude, longitude pair needs no index.

Each result is a tab-separated label, latitude and longitude. Empty output means no matches, including a missing optional place index. Invalid input or an unreadable required index reports an error on stderr and exits with status 1.

## Index layout

The shared lookup opens SQLite files with `user_version=1` read-only. Under `addr/`, `NA0.db` through `NA9.db` partition addresses by the last digit in the house number. An explicit Arizona search or a missing partition selects `AZ.db`. Place names use `POI.db`. See [test_search.py](test_search.py) for schema and key examples.

The CLI uses [civic.h](civic.h) and [regions.inc](regions.inc) directly. It exercises destination lookup only. It does not install software, calculate routes or access a vehicle.
