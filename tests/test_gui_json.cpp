#include "../src/gui/json.hpp"

#include <cassert>
#include <string>

int main()
{
    using namespace o2n::gui::json;
    Value value;
    for (const auto* text : {"0", "-0", "12", "-1.25e+3", "0.5", "[1, 2e-2]"}) {
        assert(parse(text, value));
    }
    for (const auto* text : {"+1", "01", "-01", "1.", ".5", "1e", "1e+", "1-2",
                             "1e9999", "[01]", "[1,]", "--1"}) {
        std::string error;
        assert(!parse(text, value, &error));
        assert(!error.empty());
    }
    assert(parse("{\"message\":\"ok\",\"count\":3}", value));
    assert(value["message"].str() == "ok");
    assert(value["count"].num() == 3);
}
