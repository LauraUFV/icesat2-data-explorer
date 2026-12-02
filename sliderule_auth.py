"""Interactive SlideRule public-cluster authorization for the QGIS plugin.

Device-flow routes and response fields follow the SlideRule 5.5.0 client:
https://github.com/SlideRuleEarth/sliderule/blob/v5.5.0/clients/python/sliderule/session.py
Unlike its console workflow, this module uses Qt signals and keeps credentials
in memory only. It never asks for a GitHub password or personal access token.
"""
from __future__ import annotations

import logging
import re
import time

from qgis.PyQt.QtCore import pyqtSignal
from qgis.core import QgsTask

LOGIN_BASE = "https://login.slideruleearth.io/auth/github/device"
GITHUB_DEVICE_URL = "https://github.com/login/device"


class AuthenticationRequired(RuntimeError):
    pass


def is_auth_error(error):
    text = str(error).lower()
    return isinstance(error, AuthenticationRequired) or "invalid access token" in text


class SlideRuleAuthorization:
    """One in-memory credential shared by the four product workflows.

    Each download gets its own SDK session (and Arrow transfer state).
    No SDK global session is modified, and no credential is written to disk.
    """
    def __init__(self):
        self._credential = None

    def clear(self):
        self._credential = None

    def accept(self, credential):
        self._credential = credential

    def ready(self):
        credential = self._credential
        return bool(credential and credential[1] > time.time() + 30)

    @staticmethod
    def _make_session(credential):
        from sliderule import sliderule as sdk
        token, expiry = credential
        session = sdk.create_session(
            domain="slideruleearth.io", cluster="sliderule",
            verbose=True, loghandler=logging.NullHandler(),
            logname="icesat2_data_explorer.sliderule", rethrow=True,
        )
        # SlideRule 5.5.0 Session uses ps_access_token to build its bearer header.
        session.logger.propagate = False
        session.ps_access_token = token
        session.ps_token_exp = expiry
        try:
            if not sdk.check_version(session=session):
                raise RuntimeError("SlideRule version check failed.")
        except Exception:
            session.session.close()
            raise
        return session

    def connect(self):
        if not self.ready():
            self.clear()
            raise AuthenticationRequired("SlideRule sign-in is required. Click Sign in with GitHub and retry the download.")
        try:
            return self._make_session(self._credential)
        except Exception as error:
            if is_auth_error(error):
                self.clear()
                raise AuthenticationRequired("SlideRule rejected the session. Sign in with GitHub again and retry.") from None
            raise

    def request(self, session, method, *args, **kwargs):
        if not self.ready():
            self.clear()
            raise AuthenticationRequired("SlideRule session expired. Sign in with GitHub again and retry the download.")
        try:
            return method(*args, session=session, **kwargs)
        except Exception as error:
            if is_auth_error(error):
                self.clear()
                raise AuthenticationRequired("SlideRule rejected the session. Sign in with GitHub again and retry.") from None
            raise


class SlideRuleLoginTask(QgsTask):
    code_ready = pyqtSignal(str)

    def __init__(self):
        super().__init__("Sign in to SlideRule", QgsTask.Flag.CanCancel)
        self.credential = None
        self.error_message = ""

    def _wait(self, seconds, deadline):
        until = min(time.monotonic() + seconds, deadline)
        while time.monotonic() < until:
            if self.isCanceled():
                return False
            time.sleep(min(0.25, max(0, until - time.monotonic())))
        return not self.isCanceled() and time.monotonic() < deadline

    def run(self):
        try:
            import requests
            with requests.Session() as http:
                if self.isCanceled():
                    return False
                response = http.post(LOGIN_BASE, timeout=(10, 20), allow_redirects=False)
                response.raise_for_status()
                info = response.json()
                code = info["user_code"]
                device_code = info["device_code"]
                if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9-]{4,32}", code):
                    raise ValueError("Invalid authorization code returned by SlideRule.")
                if not isinstance(device_code, str) or not device_code:
                    raise ValueError("Invalid device authorization response.")
                interval = max(5.0, float(info.get("interval", 5)))
                deadline = time.monotonic() + min(900.0, float(info.get("expires_in", 900)))
                if self.isCanceled():
                    return False
                self.code_ready.emit(code)
                while self._wait(interval, deadline):
                    response = http.post(LOGIN_BASE + "/poll", json={"device_code": device_code}, timeout=(10, 20), allow_redirects=False)
                    response.raise_for_status()
                    result = response.json()
                    if self.isCanceled():
                        return False
                    status = result.get("status")
                    if status == "success":
                        token = result["token"]
                        expiry = float(result["metadata"]["exp"])
                        if not isinstance(token, str) or not token or expiry <= time.time() + 30:
                            raise ValueError("Invalid or expired session returned by SlideRule.")
                        credential = (token, expiry)
                        # Only report success once the data service accepts the token.
                        session = SlideRuleAuthorization._make_session(credential)
                        session.session.close()
                        if self.isCanceled():
                            return False
                        self.credential = credential
                        return True
                    if status != "pending":
                        self.error_message = "GitHub authorization was denied or failed. Try signing in again."
                        return False
                    interval = max(interval, float(result.get("interval", interval)))
                if not self.isCanceled():
                    self.error_message = "The authorization code expired. Click Sign in with GitHub to try again."
                return False
        except Exception as error:
            # Do not include server response bodies, tokens or device codes in logs.
            if is_auth_error(error):
                self.error_message = "SlideRule rejected the new authorization. Try signing in again."
            else:
                self.error_message = f"Unable to complete SlideRule authorization ({type(error).__name__}). Check your connection and try again."
            return False
