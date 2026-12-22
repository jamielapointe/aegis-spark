# cmake/Coverage.cmake
# Configures LLVM/Clang source-based code coverage (-fprofile-instr-generate
# -fcoverage-mapping) and llvm-profdata / llvm-cov report generation.

include_guard(GLOBAL)

add_library(project_coverage INTERFACE)

option(ENABLE_COVERAGE "Enable LLVM source-based code coverage" OFF)

if(ENABLE_COVERAGE)
    if(CMAKE_CXX_COMPILER_ID MATCHES "^(Clang|AppleClang)$")
        target_compile_options(
            project_coverage
            INTERFACE "$<BUILD_INTERFACE:-fprofile-instr-generate;-fcoverage-mapping;-O0;-g>"
        )
        target_link_options(
            project_coverage
            INTERFACE "$<BUILD_INTERFACE:-fprofile-instr-generate>"
        )

        find_program(LLVM_PROFDATA_PROGRAM llvm-profdata REQUIRED)
        find_program(LLVM_COV_PROGRAM llvm-cov REQUIRED)

        add_custom_target(
            coverage-report
            COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/coverage"
            COMMAND
                "${CMAKE_COMMAND}" -E env
                "LLVM_PROFILE_FILE=${CMAKE_BINARY_DIR}/coverage/default-%p.profraw"
                "${CMAKE_CTEST_COMMAND}" --output-on-failure
            COMMAND
                sh -c
                "\"${LLVM_PROFDATA_PROGRAM}\" merge -sparse \"${CMAKE_BINARY_DIR}\"/coverage/default-*.profraw -o \"${CMAKE_BINARY_DIR}/coverage/merged.profdata\" && \"${LLVM_COV_PROGRAM}\" report \"${CMAKE_BINARY_DIR}/bin/aegis_spark_gtest\" -instr-profile=\"${CMAKE_BINARY_DIR}/coverage/merged.profdata\""
            WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
            COMMENT "Generating LLVM source-based coverage report"
            VERBATIM
        )
    elseif(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        target_compile_options(project_coverage INTERFACE "$<BUILD_INTERFACE:--coverage;-O0;-g>")
        target_link_options(project_coverage INTERFACE "$<BUILD_INTERFACE:--coverage>")
    endif()
endif()
