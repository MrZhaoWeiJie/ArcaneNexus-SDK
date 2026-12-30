#pragma once
#include "ArcaneResources.h"
#include <exception>
#include <stdexcept>
#include <string>
#include <utility>

namespace arcane::sdk
{
// The plugin owns these copies. The host never frees plugin memory.
class ResourceClient
{
    ArcaneResources const& api_;
    struct Result {
        std::string data, version, error;
        std::exception_ptr failure;
        static void ARCANE_PLUGIN_CALL Copy(void* context, char const* error, char const* data,
            size_t length, char const* version) noexcept
        {
            auto& out=*static_cast<Result*>(context);
            try {
                if (error) out.error=error;
                else {
                    if (length) out.data.assign(data,length);
                    if (version) out.version=version;
                }
            } catch (...) { out.failure=std::current_exception(); }
        }
        void Check(int32_t code) const
        {
            if (failure) std::rethrow_exception(failure);
            if (code!=ARCANE_PLUGIN_OK || !error.empty())
                throw std::runtime_error(error.empty()?"resource_unavailable":error);
        }
    };
public:
    explicit ResourceClient(ArcaneResources const& api) : api_(api) {}
    std::string Query(std::string const& request) const
    {
        Result result;
        result.Check(api_.query(api_.context,request.c_str(),&result,Result::Copy));
        return std::move(result.data);
    }
    std::pair<std::string,std::string> ReadVersioned(std::string const& path) const
    {
        if (path.find('\0')!=std::string::npos) throw std::invalid_argument("invalid_path");
        Result result;
        result.Check(api_.read(api_.context,path.c_str(),&result,Result::Copy));
        return {std::move(result.data),std::move(result.version)};
    }
};
}
