#include "../src/gui/proc.hpp"

#include <cassert>
#include <string>

int main()
{
    using o2n::gui::Process;
    Process process;
    std::string error, line;
    assert(process.start({"/bin/sh", "-c", "printf 'first\\r\\nsecond\\nlast'; exit 7"},
                         {}, error));
    assert(process.readLine(line) && line == "first");
    assert(process.readLine(line) && line == "second");
    assert(process.readLine(line) && line == "last");
    assert(!process.readLine(line));
    assert(process.wait() == 7);
}
