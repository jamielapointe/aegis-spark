# cmake/Dependencies.cmake
# Hermetic dependency discovery via find_package(CONFIG) against Pixi ($CONDA_PREFIX)
# or a target sysroot. FetchContent and ExternalProject_Add are strictly forbidden.

include_guard(GLOBAL)

if(BUILD_TESTING)
    if(NOT CMAKE_CROSSCOMPILING)
        find_package(GTest CONFIG REQUIRED)
        find_package(benchmark CONFIG QUIET)
    elseif(NOT AEGIS_FREESTANDING_CROSS_CHECK)
        find_package(GTest CONFIG QUIET)
    endif()
endif()
