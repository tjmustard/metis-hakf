"""The TJ-run live harness: shadow judges, a route diff, a pre-spend preflight and output guards.

Nothing here touches the network on its own. The live tests (``tests/live/``) wire real models
into these pieces; everything below is exercised offline with stubs and mocks.
"""
