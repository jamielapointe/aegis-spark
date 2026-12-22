# cmake/SparkTargets.cmake
# Out-of-source SPARK Ada 2022 static library and executable orchestration
# under ${CMAKE_BINARY_DIR}/spark via -XAEGIS_BUILD_ROOT=${CMAKE_BINARY_DIR}/spark,
# supporting native host SIL via Alire and cross aarch64 (Linux & QNX) via
# commercial GNAT Pro or auto-discovered gnat_aarch64_elf ZFP PIC archives.

include_guard(GLOBAL)

find_package(Alire)

if(CMAKE_GENERATOR MATCHES "Ninja")
    set_property(GLOBAL APPEND PROPERTY JOB_POOLS alire_gprbuild_pool=1)
    set(AEGIS_ALIRE_JOB_POOL JOB_POOL alire_gprbuild_pool)
else()
    set(AEGIS_ALIRE_JOB_POOL "")
endif()

set(AEGIS_SPARK_BUILD_ROOT "${CMAKE_BINARY_DIR}/spark")
set(AEGIS_SPARK_LIB_ARCHIVE "${AEGIS_SPARK_BUILD_ROOT}/lib/libaegis_spark.a")
set(AEGIS_SPARK_RUNTIME_LIBS "")

if(CMAKE_BUILD_TYPE STREQUAL "Debug")
    set(_aegis_spark_profile "development")
else()
    set(_aegis_spark_profile "release")
endif()

set(AEGIS_ADA_TARGET
    ""
    CACHE STRING
    "Optional cross GNAT target triple (e.g. aarch64-nto-qnx or aarch64-elf)"
)
set(AEGIS_ADA_RTS "" CACHE STRING "Optional cross GNAT runtime name or path")
option(
    AEGIS_ENABLE_CROSS_SPARK
    "Enable cross-compiled SPARK Ada 2022 static kernel when cross GNAT is available"
    ON
)

file(
    GLOB_RECURSE AEGIS_SPARK_ADA_SOURCES
    CONFIGURE_DEPENDS
    "${CMAKE_SOURCE_DIR}/src/*.ads"
    "${CMAKE_SOURCE_DIR}/src/*.adb"
)

file(
    GLOB_RECURSE AEGIS_SPARK_AUNIT_SOURCES
    CONFIGURE_DEPENDS
    "${CMAKE_SOURCE_DIR}/tests/aunit/src/*.ads"
    "${CMAKE_SOURCE_DIR}/tests/aunit/src/*.adb"
)

if(NOT CMAKE_CROSSCOMPILING AND Alire_FOUND AND AEGIS_TARGET_MODE STREQUAL "host_sim")
    set(AEGIS_SPARK_DEMO_BINARY "${AEGIS_SPARK_BUILD_ROOT}/bin/aegis_spark")
    set(AEGIS_SPARK_AUNIT_BINARY "${AEGIS_SPARK_BUILD_ROOT}/bin/aunit_runner")

    add_custom_command(
        OUTPUT "${AEGIS_SPARK_LIB_ARCHIVE}" "${AEGIS_SPARK_DEMO_BINARY}"
        COMMAND
            "${CMAKE_COMMAND}" -E make_directory "${AEGIS_SPARK_BUILD_ROOT}/lib"
            "${AEGIS_SPARK_BUILD_ROOT}/bin"
        COMMAND "${Alire_EXECUTABLE}" --non-interactive build --stop-after=post-fetch
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P aegis_spark_lib.gpr
            "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
            "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
            "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}"
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P aegis_spark.gpr
            "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
            "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
            "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}"
        WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        DEPENDS
            "${CMAKE_SOURCE_DIR}/alire.toml"
            "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
            "${CMAKE_SOURCE_DIR}/aegis_spark.gpr"
            "${CMAKE_SOURCE_DIR}/gnat.adc"
            "${CMAKE_SOURCE_DIR}/src/halos_c_logger.c"
            "${CMAKE_SOURCE_DIR}/src/halos_c_logger.h"
            ${AEGIS_SPARK_ADA_SOURCES}
        COMMENT "Building out-of-source SPARK Ada 2022 static library and host demo via Alire"
        ${AEGIS_ALIRE_JOB_POOL}
        VERBATIM
    )

    add_custom_target(
        aegis_spark_core
        ALL
        DEPENDS "${AEGIS_SPARK_LIB_ARCHIVE}" "${AEGIS_SPARK_DEMO_BINARY}"
    )

    if(Alire_GNAT_RUNTIME_LIBRARY)
        set(AEGIS_SPARK_RUNTIME_LIBS "${Alire_GNAT_RUNTIME_LIBRARY}")
    endif()

    add_library(AegisSpark::aegis_spark STATIC IMPORTED GLOBAL)
    set_target_properties(
        AegisSpark::aegis_spark
        PROPERTIES
            IMPORTED_LOCATION "${AEGIS_SPARK_LIB_ARCHIVE}"
            INTERFACE_LINK_LIBRARIES "${AEGIS_SPARK_RUNTIME_LIBS};${CMAKE_DL_LIBS}"
    )
    add_dependencies(AegisSpark::aegis_spark aegis_spark_core)

    if(BUILD_TESTING)
        add_custom_command(
            OUTPUT "${AEGIS_SPARK_AUNIT_BINARY}"
            COMMAND
                "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P
                tests/aunit/aegis_spark_tests.gpr "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
                "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
                "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}"
            WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
            DEPENDS
                "${AEGIS_SPARK_LIB_ARCHIVE}"
                "${CMAKE_SOURCE_DIR}/tests/aunit/aegis_spark_tests.gpr"
                "${CMAKE_SOURCE_DIR}/tests/aunit/gnat_test.adc"
                "${CMAKE_SOURCE_DIR}/tests/aunit/gnat_test_validation.adc"
                "${CMAKE_SOURCE_DIR}/src/halos_c_logger.c"
                "${CMAKE_SOURCE_DIR}/src/halos_c_logger.h"
                ${AEGIS_SPARK_AUNIT_SOURCES}
            COMMENT "Building out-of-source AUnit native test runner via Alire"
            ${AEGIS_ALIRE_JOB_POOL}
            VERBATIM
        )

        add_custom_target(aegis_spark_aunit ALL DEPENDS "${AEGIS_SPARK_AUNIT_BINARY}")
        add_dependencies(aegis_spark_aunit aegis_spark_core)
    endif()
elseif(
    CMAKE_CROSSCOMPILING
    AND AEGIS_ENABLE_CROSS_SPARK
    AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$"
)
    block(
        SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS
        PROPAGATE
            _cross_spark_mode
            _cross_gprbuild_bin
            _cross_toolchain_bin_dir
            _cross_gnat_runtime_lib
    )
        set(_cross_spark_mode "NONE")
        set(_cross_gprbuild_bin "")
        set(_cross_toolchain_bin_dir "")
        set(_cross_gnat_runtime_lib "")

        set(_alire_aarch64_globs
            "$ENV{HOME}/.local/share/alire/toolchains/gnat_aarch64_elf*/bin"
            "$ENV{HOME}/.config/alire/cache/dependencies/gnat_aarch64_elf*/bin"
        )
        set(_alire_gprbuild_globs
            "$ENV{HOME}/.local/share/alire/toolchains/gprbuild*/bin"
            "$ENV{HOME}/.config/alire/cache/dependencies/gprbuild*/bin"
        )
        if(DEFINED ENV{XDG_DATA_HOME})
            list(
                APPEND _alire_aarch64_globs
                "$ENV{XDG_DATA_HOME}/alire/toolchains/gnat_aarch64_elf*/bin"
            )
            list(APPEND _alire_gprbuild_globs "$ENV{XDG_DATA_HOME}/alire/toolchains/gprbuild*/bin")
        endif()
        file(GLOB _alire_aarch64_bins ${_alire_aarch64_globs})
        file(GLOB _alire_gprbuild_bins ${_alire_gprbuild_globs})

        if(NOT "${AEGIS_ADA_TARGET}" STREQUAL "")
            find_program(
                _pro_gcc
                NAMES "${AEGIS_ADA_TARGET}-gcc"
                HINTS ${_alire_aarch64_bins}
                NO_CMAKE_FIND_ROOT_PATH
            )
            find_program(
                _pro_gprbuild
                NAMES gprbuild
                HINTS ${_alire_gprbuild_bins}
                NO_CMAKE_FIND_ROOT_PATH
            )
            if(_pro_gcc AND _pro_gprbuild)
                set(_cross_spark_mode "GNAT_PRO")
                set(_cross_gprbuild_bin "${_pro_gprbuild}")
                cmake_path(GET _pro_gcc PARENT_PATH _cross_toolchain_bin_dir)

                find_program(
                    _pro_gnatls
                    NAMES "${AEGIS_ADA_TARGET}-gnatls"
                    HINTS "${_cross_toolchain_bin_dir}"
                    NO_CMAKE_FIND_ROOT_PATH
                )
                if(_pro_gnatls)
                    set(_gnatls_cmd "${_pro_gnatls}" -v)
                    if(NOT "${AEGIS_ADA_RTS}" STREQUAL "")
                        list(APPEND _gnatls_cmd "--RTS=${AEGIS_ADA_RTS}")
                    endif()
                    execute_process(
                        COMMAND ${_gnatls_cmd}
                        RESULT_VARIABLE _pro_ls_rc
                        OUTPUT_VARIABLE _pro_ls_out
                        ERROR_QUIET
                        TIMEOUT 30
                    )
                    if(_pro_ls_rc EQUAL 0 AND _pro_ls_out MATCHES "([^ \r\n]+adalib)")
                        find_library(
                            _pro_gnat_lib
                            NAMES libgnat_pic.a libgnat.a gnat
                            PATHS "${CMAKE_MATCH_1}"
                            NO_DEFAULT_PATH
                            NO_CMAKE_FIND_ROOT_PATH
                        )
                        if(_pro_gnat_lib)
                            set(_cross_gnat_runtime_lib "${_pro_gnat_lib}")
                        endif()
                    endif()
                endif()
            endif()
        else()
            find_program(
                _elf_gcc
                NAMES aarch64-elf-gcc
                HINTS ${_alire_aarch64_bins}
                NO_CMAKE_FIND_ROOT_PATH
            )
            find_program(
                _elf_gprbuild
                NAMES gprbuild
                HINTS ${_alire_gprbuild_bins}
                NO_CMAKE_FIND_ROOT_PATH
            )
            if(_elf_gcc AND _elf_gprbuild)
                set(_cross_spark_mode "ZFP_DIRECT")
                set(_cross_gprbuild_bin "${_elf_gprbuild}")
                cmake_path(GET _elf_gcc PARENT_PATH _cross_toolchain_bin_dir)
                set(_cross_gnat_runtime_lib "${AEGIS_SPARK_BUILD_ROOT}/rts/lib/libgnat.a")
            elseif(Alire_FOUND AND EXISTS "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/alire.toml")
                execute_process(
                    COMMAND
                        "${Alire_EXECUTABLE}" --non-interactive exec -- aarch64-elf-gcc -dumpmachine
                    WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64"
                    RESULT_VARIABLE _alr_elf_rc
                    OUTPUT_QUIET
                    ERROR_QUIET
                    TIMEOUT 180
                )
                if(_alr_elf_rc EQUAL 0)
                    set(_cross_spark_mode "ZFP_ALIRE")
                    set(_cross_gnat_runtime_lib "${AEGIS_SPARK_BUILD_ROOT}/rts/lib/libgnat.a")
                endif()
            endif()
        endif()
    endblock()

    if(NOT _cross_spark_mode STREQUAL "NONE")
        file(
            GLOB_RECURSE _aegis_zfp_rts_sources
            CONFIGURE_DEPENDS
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts/src/*"
        )

        if(Alire_FOUND)
            set(_ensure_alire_cfg_cmd
                "${Alire_EXECUTABLE}"
                --non-interactive
                build
                --stop-after=post-fetch
            )
        else()
            set(_ensure_alire_cfg_cmd "${CMAKE_COMMAND}" -E true)
        endif()

        if(_cross_spark_mode STREQUAL "GNAT_PRO")
            cmake_path(GET _cross_gprbuild_bin PARENT_PATH _gprbuild_dir)
            add_custom_command(
                OUTPUT "${AEGIS_SPARK_LIB_ARCHIVE}"
                COMMAND "${CMAKE_COMMAND}" -E make_directory "${AEGIS_SPARK_BUILD_ROOT}/lib"
                COMMAND ${_ensure_alire_cfg_cmd}
                COMMAND
                    "${CMAKE_COMMAND}" -E env
                    "PATH=${_cross_toolchain_bin_dir}:${_gprbuild_dir}:$ENV{PATH}"
                    "${_cross_gprbuild_bin}" -P "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
                    "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
                    "-XAEGIS_ADA_TARGET=${AEGIS_ADA_TARGET}" "-XAEGIS_ADA_RTS=${AEGIS_ADA_RTS}"
                    "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}" "-XAEGIS_PIC=true"
                WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
                DEPENDS
                    "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "${CMAKE_SOURCE_DIR}/gnat.adc"
                    ${AEGIS_SPARK_ADA_SOURCES}
                COMMENT "Cross-compiling SPARK Ada 2022 kernel via GNAT Pro (${AEGIS_ADA_TARGET})"
                ${AEGIS_ALIRE_JOB_POOL}
                VERBATIM
            )
            add_custom_target(aegis_spark_core ALL DEPENDS "${AEGIS_SPARK_LIB_ARCHIVE}")
        elseif(_cross_spark_mode STREQUAL "ZFP_DIRECT")
            cmake_path(GET _cross_gprbuild_bin PARENT_PATH _gprbuild_dir)
            add_custom_command(
                OUTPUT "${AEGIS_SPARK_LIB_ARCHIVE}" "${_cross_gnat_runtime_lib}"
                COMMAND
                    "${CMAKE_COMMAND}" -E make_directory "${AEGIS_SPARK_BUILD_ROOT}/lib"
                    "${AEGIS_SPARK_BUILD_ROOT}/rts"
                COMMAND
                    "${CMAKE_COMMAND}" -E copy_directory
                    "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts"
                    "${AEGIS_SPARK_BUILD_ROOT}/rts"
                COMMAND ${_ensure_alire_cfg_cmd}
                COMMAND
                    "${CMAKE_COMMAND}" -E env
                    "PATH=${_cross_toolchain_bin_dir}:${_gprbuild_dir}:$ENV{PATH}"
                    "${_cross_gprbuild_bin}" -P "${AEGIS_SPARK_BUILD_ROOT}/rts/rts.gpr" -cargs -fPIC
                COMMAND
                    "${CMAKE_COMMAND}" -E env
                    "PATH=${_cross_toolchain_bin_dir}:${_gprbuild_dir}:$ENV{PATH}"
                    "${_cross_gprbuild_bin}" -P "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
                    "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
                    "-XAEGIS_ADA_TARGET=aarch64-elf" "-XAEGIS_ADA_RTS=${AEGIS_SPARK_BUILD_ROOT}/rts"
                    "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}" "-XAEGIS_PIC=true"
                WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
                DEPENDS
                    "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "${CMAKE_SOURCE_DIR}/gnat.adc"
                    "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts/rts.gpr"
                    ${_aegis_zfp_rts_sources}
                    ${AEGIS_SPARK_ADA_SOURCES}
                COMMENT "Cross-compiling Gold-proved SPARK Ada 2022 ZFP PIC kernel (aarch64-elf)"
                ${AEGIS_ALIRE_JOB_POOL}
                VERBATIM
            )
            add_custom_target(
                aegis_spark_core
                ALL
                DEPENDS "${AEGIS_SPARK_LIB_ARCHIVE}" "${_cross_gnat_runtime_lib}"
            )
        elseif(_cross_spark_mode STREQUAL "ZFP_ALIRE")
            add_custom_command(
                OUTPUT "${AEGIS_SPARK_LIB_ARCHIVE}" "${_cross_gnat_runtime_lib}"
                COMMAND
                    "${CMAKE_COMMAND}" -E make_directory "${AEGIS_SPARK_BUILD_ROOT}/lib"
                    "${AEGIS_SPARK_BUILD_ROOT}/rts"
                COMMAND
                    "${CMAKE_COMMAND}" -E copy_directory
                    "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts"
                    "${AEGIS_SPARK_BUILD_ROOT}/rts"
                COMMAND ${_ensure_alire_cfg_cmd}
                COMMAND
                    "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P
                    "${AEGIS_SPARK_BUILD_ROOT}/rts/rts.gpr" -cargs -fPIC
                COMMAND
                    "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P
                    "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_BUILD_ROOT}"
                    "-XAEGIS_SPARK_BUILD_PROFILE=${_aegis_spark_profile}"
                    "-XAEGIS_ADA_TARGET=aarch64-elf" "-XAEGIS_ADA_RTS=${AEGIS_SPARK_BUILD_ROOT}/rts"
                    "-XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}" "-XAEGIS_PIC=true"
                WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64"
                DEPENDS
                    "${CMAKE_SOURCE_DIR}/aegis_spark_lib.gpr"
                    "${CMAKE_SOURCE_DIR}/gnat.adc"
                    "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/alire.toml"
                    "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts/rts.gpr"
                    ${_aegis_zfp_rts_sources}
                    ${AEGIS_SPARK_ADA_SOURCES}
                COMMENT
                    "Cross-compiling Gold-proved SPARK Ada 2022 ZFP PIC kernel via Alire (aarch64-elf)"
                ${AEGIS_ALIRE_JOB_POOL}
                VERBATIM
            )
            add_custom_target(
                aegis_spark_core
                ALL
                DEPENDS "${AEGIS_SPARK_LIB_ARCHIVE}" "${_cross_gnat_runtime_lib}"
            )
        endif()

        if(EXISTS "${CMAKE_SOURCE_DIR}/src/aegis_zfp_runtime.c")
            add_library(aegis_zfp_runtime STATIC)
            target_sources(
                aegis_zfp_runtime
                PRIVATE
                    FILE_SET sources
                        TYPE SOURCES
                        BASE_DIRS "${CMAKE_SOURCE_DIR}/src"
                        FILES "${CMAKE_SOURCE_DIR}/src/aegis_zfp_runtime.c"
            )
            target_include_directories(
                aegis_zfp_runtime
                PRIVATE "${CMAKE_SOURCE_DIR}/include" "${CMAKE_SOURCE_DIR}/src"
            )
            target_link_libraries(
                aegis_zfp_runtime
                PRIVATE
                    "$<BUILD_LOCAL_INTERFACE:project_options;project_warnings;project_architecture>"
            )
            list(APPEND AEGIS_SPARK_RUNTIME_LIBS aegis_zfp_runtime)
        endif()

        if(NOT "${_cross_gnat_runtime_lib}" STREQUAL "")
            list(PREPEND AEGIS_SPARK_RUNTIME_LIBS "${_cross_gnat_runtime_lib}")
        endif()

        add_library(AegisSpark::aegis_spark STATIC IMPORTED GLOBAL)
        set_target_properties(
            AegisSpark::aegis_spark
            PROPERTIES
                IMPORTED_LOCATION "${AEGIS_SPARK_LIB_ARCHIVE}"
                INTERFACE_LINK_LIBRARIES "${AEGIS_SPARK_RUNTIME_LIBS}"
        )
        add_dependencies(AegisSpark::aegis_spark aegis_spark_core)

        message(
            STATUS
            "Cross SPARK Ada 2022 kernel enabled (${_cross_spark_mode}, mode=${AEGIS_TARGET_MODE})"
        )
    else()
        message(
            STATUS
            "No cross Ada compiler (gnat_aarch64_elf or GNAT Pro) found; building pure C23/C++23 cross targets"
        )
    endif()
elseif(NOT Alire_FOUND)
    message(STATUS "Alire (alr) not found; skipping SPARK Ada targets")
endif()
