# Copyright (c) 2023-present The Bitcoin Core developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://opensource.org/license/mit/.

function(generate_setup_nsi)
  set(abs_top_srcdir ${PROJECT_SOURCE_DIR})
  set(abs_top_builddir ${PROJECT_BINARY_DIR})
  set(CLIENT_URL ${PROJECT_HOMEPAGE_URL})
  set(CLIENT_TARNAME "sha256coin")
  set(BITCOIN_WRAPPER_NAME "sha256coin")
  set(BITCOIN_GUI_NAME "sha256coin-qt")
  set(BITCOIN_DAEMON_NAME "sha256coind")
  set(BITCOIN_CLI_NAME "sha256coin-cli")
  set(BITCOIN_TX_NAME "sha256coin-tx")
  set(BITCOIN_WALLET_TOOL_NAME "sha256coin-wallet")
  set(BITCOIN_TEST_NAME "test_sha256coin")
  set(EXEEXT ${CMAKE_EXECUTABLE_SUFFIX})
  configure_file(${PROJECT_SOURCE_DIR}/share/setup.nsi.in ${PROJECT_BINARY_DIR}/sha256coin-win64-setup.nsi USE_SOURCE_PERMISSIONS @ONLY)
endfunction()
