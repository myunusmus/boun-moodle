"""Clients for external REST services (owner: Person 3).

Rules for every client in this package:
  * always pass `timeout=current_app.config["EXTERNAL_TIMEOUT"]` to requests;
  * convert network errors / non-2xx responses into ExternalServiceError (-> 502);
  * return plain dicts/lists, never `requests.Response` objects;
  * tests must mock the HTTP call (see tests/test_holidays.py), never hit the network.
"""
