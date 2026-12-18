cmake_minimum_required(VERSION 3.16)

# 035 ZCode-D: WDT-fixed selftest + 12-item 6s mic recorder (offline build only).
set(EXTRA_COMPONENT_DIRS "<SG>/transition-20261130/m31-full/harness/codex-dialogue/managed_components")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(hw_es035)
