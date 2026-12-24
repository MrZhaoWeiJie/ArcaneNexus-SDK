#include <cstdint>

// Optional backend for shot_service.py, loaded in the MCP process only.
// Keep the same integer units and inclusive rule as the Python tool schema.
// Return -1 on invalid input. Widen before subtraction for the full int32 range.
extern "C" __declspec(dllexport) std::int64_t __cdecl shot_count(
    std::int32_t start, std::int32_t end, std::int32_t inclusive) noexcept
{
    if (end < start || (inclusive != 0 && inclusive != 1)) return -1;
    return static_cast<std::int64_t>(end) - start + inclusive;
}
