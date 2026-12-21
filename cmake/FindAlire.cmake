# cmake/FindAlire.cmake
#[=======================================================================[.rst:
FindAlire
---------

Finds the Alire package manager (`alr`) for Ada 2022 and SPARK projects.

Imported Targets
^^^^^^^^^^^^^^^^

``Alire::alr``
  The Alire executable.

Result Variables
^^^^^^^^^^^^^^^^

``Alire_FOUND``
  True if `alr` was found on the system.
``Alire_EXECUTABLE``
  The absolute path to the `alr` executable.
``Alire_VERSION``
  The version of `alr` found (e.g. 2.1.1).
``Alire_GNAT_RUNTIME_LIBRARY``
  The absolute path to the host GNAT runtime library `libgnat_pic.a` / `libgnat.a`.
#]=======================================================================]

find_program(
    Alire_EXECUTABLE
    NAMES alr
    HINTS "$ENV{HOME}/.local/bin" "/opt/homebrew/bin" "/usr/local/bin"
    CMAKE_FIND_ROOT_PATH_BOTH
    DOC "Alire package manager for Ada 2022 and SPARK"
)

block(
    SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS
    PROPAGATE Alire_FOUND ALIRE_FOUND Alire_VERSION Alire_GNAT_RUNTIME_LIBRARY
)
    if(Alire_EXECUTABLE)
        execute_process(
            COMMAND "${Alire_EXECUTABLE}" --version
            OUTPUT_VARIABLE _alr_version_raw
            ERROR_QUIET
            OUTPUT_STRIP_TRAILING_WHITESPACE
            TIMEOUT 30
        )

        if(_alr_version_raw MATCHES "alr[ ]+([0-9]+\\.[0-9]+\\.[0-9]+)")
            set(Alire_VERSION "${CMAKE_MATCH_1}")
        endif()

        if(NOT CMAKE_CROSSCOMPILING)
            execute_process(
                COMMAND "${Alire_EXECUTABLE}" --non-interactive exec -- gnatls -v
                WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
                RESULT_VARIABLE _gnatls_rc
                OUTPUT_VARIABLE _gnatls_out
                ERROR_QUIET
                TIMEOUT 120
            )

            if(_gnatls_rc EQUAL 0)
                if(
                    _gnatls_out
                        MATCHES
                        "Object Search Path:[ \r\n]+<Current_Directory>[ \r\n]+([^ \r\n]+adalib)"
                )
                    set(_alire_adalib_dir "${CMAKE_MATCH_1}")
                elseif(_gnatls_out MATCHES "([^ \r\n]+adalib)")
                    set(_alire_adalib_dir "${CMAKE_MATCH_1}")
                endif()

                if(_alire_adalib_dir)
                    if(Alire_GNAT_RUNTIME_LIBRARY)
                        cmake_path(GET Alire_GNAT_RUNTIME_LIBRARY PARENT_PATH _cached_adalib_dir)
                        if(NOT _cached_adalib_dir STREQUAL "${_alire_adalib_dir}")
                            unset(Alire_GNAT_RUNTIME_LIBRARY)
                            unset(Alire_GNAT_RUNTIME_LIBRARY CACHE)
                        endif()
                    endif()
                    find_library(
                        Alire_GNAT_RUNTIME_LIBRARY
                        NAMES libgnat_pic.a libgnat.a gnat
                        PATHS "${_alire_adalib_dir}"
                        NO_DEFAULT_PATH
                        NO_CMAKE_FIND_ROOT_PATH
                    )
                endif()
            endif()
        endif()
    endif()

    include(FindPackageHandleStandardArgs)
    find_package_handle_standard_args(
        Alire
        REQUIRED_VARS Alire_EXECUTABLE
        VERSION_VAR Alire_VERSION
    )
endblock()

if(Alire_FOUND AND NOT TARGET Alire::alr)
    add_executable(Alire::alr IMPORTED GLOBAL)
    set_target_properties(Alire::alr PROPERTIES IMPORTED_LOCATION "${Alire_EXECUTABLE}")
endif()
