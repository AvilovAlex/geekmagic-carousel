#include <realm.hpp>
#include <realm/db.hpp>
#include <sys/clonefile.h>
#include <unistd.h>

#include <filesystem>
#include <iostream>
#include <stdexcept>

namespace {
void printDate(realm::Timestamp stamp) {
    if (stamp.is_null())
        std::cout << "null";
    else
        std::cout << stamp.get_seconds() * 1000 + stamp.get_nanoseconds() / 1000000;
}

void printDiary(const realm::Transaction& transaction, const char* name) {
    auto babies = transaction.get_table("class_BabyItem");
    auto events = transaction.get_table("class_EventItem");
    if (!babies || !events)
        throw std::runtime_error("Unexpected diary schema");

    auto matching = babies->where().equal(babies->get_column_key("name"), name).find_all();
    if (matching.size() == 0) {
        std::cout << "null\n";
        return;
    }
    if (matching.size() != 1)
        throw std::runtime_error("Ambiguous diary profile");

    auto baby = matching.get_object(0);
    auto id = baby.get<realm::StringData>(babies->get_column_key("id"));
    auto babyId = events->get_column_key("babyId");
    auto type = events->get_column_key("type");
    auto sleep = events->where()
        .equal(babyId, id).equal(type, "sleep").find_all();
    auto start = events->get_column_key("leftStart");
    auto end = events->get_column_key("leftEnd");
    auto timerStart = events->get_column_key("singleTimerStart");
    auto daySleep = events->get_column_key("isDaySleep");

    std::cout << "{\"sleep\":[";
    for (std::size_t i = 0; i < sleep.size(); ++i) {
        if (i) std::cout << ',';
        auto event = sleep.get_object(i);
        auto started = event.get<realm::Timestamp>(start);
        auto ended = event.get<realm::Timestamp>(end);
        if (ended.is_null() && started.is_null())
            started = event.get<realm::Timestamp>(timerStart);
        std::cout << '[';
        printDate(started);
        std::cout << ',';
        printDate(ended);
        std::cout << ',' << (event.get<bool>(daySleep) ? "false" : "true");
        std::cout << ']';
    }
    auto feeding = events->where().equal(babyId, id).group()
        .equal(type, "lactation").Or().equal(type, "bottle")
        .Or().equal(type, "bottle_expressed_milk").Or().equal(type, "food")
        .end_group().find_all();
    auto rightEnd = events->get_column_key("rightEnd");
    auto entered = events->get_column_key("enteredDate");
    std::cout << "],\"feeding\":[";
    for (std::size_t i = 0; i < feeding.size(); ++i) {
        if (i) std::cout << ',';
        auto event = feeding.get_object(i);
        auto ended = std::max(event.get<realm::Timestamp>(end), event.get<realm::Timestamp>(rightEnd));
        printDate(ended.is_null() ? event.get<realm::Timestamp>(entered) : ended);
    }
    std::cout << "]}\n";
}
}

int main(int argc, char* argv[]) {
    if (argc != 3) {
        std::cerr << "Usage: baby-diary-reader PATH PROFILE\n";
        return 2;
    }
    char directory[] = "/tmp/baby-diary.XXXXXX";
    if (!mkdtemp(directory)) {
        std::cerr << "Cannot create private snapshot directory\n";
        return 1;
    }
    auto snapshot = std::filesystem::path(directory) / "diary.realm";
    int result = 0;
    try {
        // An APFS clone preserves the committed view while the application keeps writing.
        if (clonefile(argv[1], snapshot.c_str(), 0) != 0)
            throw std::system_error(errno, std::generic_category(), "Cannot snapshot Realm");
        realm::DBOptions options;
        options.is_immutable = true;
        options.allow_file_format_upgrade = false;
        auto history = realm::make_in_realm_history();
        auto db = realm::DB::create(*history, snapshot.string(), options);
        printDiary(*db->start_read(), argv[2]);
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        result = 1;
    }
    unlink(snapshot.c_str());
    rmdir(directory);
    return result;
}
