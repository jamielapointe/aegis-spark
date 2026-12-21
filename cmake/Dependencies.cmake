# cmake/Dependencies.cmake
# Hermetic dependency discovery via find_package(CONFIG) against Pixi ($CONDA_PREFIX)
# or a target sysroot. FetchContent and ExternalProject_Add are strictly forbidden.

include_guard(GLOBAL)

if(BUILD_TESTING)
    block(SCOPE_FOR DIAGNOSTICS)
        cmake_diagnostic(SET CMD_UNINITIALIZED IGNORE)
        if(NOT CMAKE_CROSSCOMPILING)
            find_package(GTest CONFIG REQUIRED)
            find_package(benchmark CONFIG QUIET)
        elseif(NOT AEGIS_FREESTANDING_CROSS_CHECK AND NOT "${CMAKE_FIND_ROOT_PATH}" STREQUAL "")
            find_package(
                GTest
                CONFIG
                QUIET
                PATHS ${CMAKE_FIND_ROOT_PATH}
                NO_DEFAULT_PATH
                NO_CMAKE_FIND_ROOT_PATH
            )
        endif()
    endblock()
endif()
