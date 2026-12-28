#include <algorithm>
#include <cmath>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <sys/stat.h>
#include <sqlite3.h>

using std::string;
using std::vector;

struct Destination { string name, lat, lon; };

static void ensure(bool ok, const char *message) {
    if (!ok) throw std::runtime_error(message);
}

static bool printable(const string &s) {
    return std::none_of(s.begin(), s.end(), [](unsigned char c) {
        return c < 32 || c == 127;
    });
}

static double coordinate(const string &s, int bound) {
    ensure(s.find_first_not_of("+-0123456789.") == string::npos, "Invalid coordinate");
    size_t used = 0;
    double value = std::stod(s, &used);
    ensure(used == s.size() && std::isfinite(value) && std::abs(value) <= bound,
           "Invalid coordinate");
    return value;
}

#include "civic.h"

int main(int argc, char **argv) try {
    ensure(argc == 2 || argc == 4, "Usage: search MAP_DIRECTORY [LAT LON]");
    double lat = 0, lon = 0;
    if (argc == 4) {
        lat = coordinate(argv[2], 89);
        lon = coordinate(argv[3], 180);
        ensure(lat > 0 && lon < 0, "Outside the North American map");
    }

    char line[129];
    ensure(bool(std::cin.getline(line, sizeof line)), "Expected up to 128 bytes");
    // getline counts the newline when present. Keep embedded NULs for validation.
    string text(line, std::cin.gcount() - (std::cin.eof() ? 0 : 1));
    ensure(text.find_first_not_of(' ') != string::npos && printable(text), "Invalid query");
    auto rows = civic::position(text);
    if (rows.empty()) {
        rows = civic::numbered(text) ? civic::query(argv[1], text, lat, lon)
                                     : civic::places(argv[1], text);
    }
    for (const auto &row : rows)
        std::cout << row.name << '\t' << row.lat << '\t' << row.lon << '\n';
    return 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
