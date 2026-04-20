"""
Instagram API wrapper using instagrapi.
Install: pip install instagrapi
"""
import json
import time
import random
from typing import Optional

import database as db


try:
    from instagrapi import Client
    from instagrapi.exceptions import (
        LoginRequired, TwoFactorRequired, BadPassword, UserNotFound,
        ClientError, ChallengeRequired
    )
    INSTAGRAPI_AVAILABLE = True
except ImportError:
    INSTAGRAPI_AVAILABLE = False


class InstagramClient:
    def __init__(self):
        self.client: Optional[object] = None
        self.account_id: Optional[int] = None
        self.username: str = ""

    def is_available(self):
        return INSTAGRAPI_AVAILABLE

    def _has_valid_session(self) -> bool:
        if not self.client:
            return False

        try:
            self.client.account_info()
            return True
        except LoginRequired:
            self.client = None
            return False
        except Exception:
            # Network hiccups should not immediately invalidate the session.
            return True

    def _build_client(self, proxy: dict = None):
        cl = Client()
        cl.delay_range = [2, 5]
        if hasattr(cl, "request_timeout"):
            cl.request_timeout = 15

        if proxy:
            proto = proxy.get("protocol", "http")
            host = proxy.get("host", "")
            port = proxy.get("port", "")
            user = proxy.get("username", "")
            pw = proxy.get("password", "")
            if user and pw:
                proxy_url = f"{proto}://{user}:{pw}@{host}:{port}"
            else:
                proxy_url = f"{proto}://{host}:{port}"
            cl.set_proxy(proxy_url)

        return cl

    def login(self, username: str, password: str, proxy: dict = None,
              session_data: str = None) -> dict:
        """
        Login to Instagram.
        Returns: {"success": bool, "session": str, "error": str}
        """
        if not INSTAGRAPI_AVAILABLE:
            return {
                "success": False,
                "session": None,
                "error": "instagrapi \ub77c\uc774\ube0c\ub7ec\ub9ac\uac00 \uc124\uce58\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.\\npip install instagrapi",
            }

        cl = self._build_client(proxy)

        try:
            if session_data:
                session = json.loads(session_data)
                cl.set_settings(session)
                cl.login(username, password)
            else:
                cl.login(username, password)

            self.client = cl
            self.username = username
            session_json = json.dumps(cl.get_settings())
            return {"success": True, "session": session_json, "error": ""}

        except BadPassword:
            return {"success": False, "session": None, "error": "\ube44\ubc00\ubc88\ud638\uac00 \ud2c0\ub838\uc2b5\ub2c8\ub2e4."}
        except TwoFactorRequired:
            return {"success": False, "session": None, "error": "2\ub2e8\uacc4 \uc778\uc99d\uc774 \ud544\uc694\ud569\ub2c8\ub2e4."}
        except ChallengeRequired:
            return {"success": False, "session": None, "error": "\uc778\uc2a4\ud0c0\uadf8\ub7a8 \ucc4c\ub9b0\uc9c0 \uc778\uc99d \ud544\uc694 (\uc571\uc5d0\uc11c \uc2b9\uc778 \ud544\uc694)"}
        except Exception as e:
            return {"success": False, "session": None, "error": str(e)}

    def ensure_login(self, account_id: int) -> dict:
        if self._has_valid_session():
            return {"success": True, "session": None, "error": ""}

        account = db.get_account(account_id)
        if not account:
            return {"success": False, "session": None, "error": "\uacc4\uc815 \uc815\ubcf4\ub97c \ucc3e\uc744 \uc218 \uc5c6\uc2b5\ub2c8\ub2e4."}

        proxy = None
        if account.get("proxy_id"):
            proxy = db.get_proxy(account["proxy_id"])

        result = self.login(
            account["username"],
            account["password"],
            proxy=proxy,
            session_data=account.get("session_data"),
        )

        if result["success"]:
            db.update_account_session(account_id, result["session"], "active")
        else:
            db.update_account_session(account_id, None, "inactive")

        return result

    def logout(self):
        if self.client:
            try:
                self.client.logout()
            except Exception:
                pass
            self.client = None

    def search_users_by_keyword(self, keyword: str, count: int = 50,
                                 delay: float = 3.0, callback=None) -> list:
        """
        Search users by keyword (hashtag or username search).
        Returns list of user dicts.
        """
        if not self.client:
            raise RuntimeError("\ub85c\uadf8\uc778\ub41c Instagram \ud074\ub77c\uc774\uc5b8\ud2b8\uac00 \uc5c6\uc2b5\ub2c8\ub2e4.")

        results = []
        try:
            medias = self.client.hashtag_medias_recent(keyword.lstrip("#"), amount=count)
            seen = set()
            for media in medias:
                user = media.user
                uid = str(user.pk)
                if uid in seen:
                    continue
                seen.add(uid)

                user_info = self._fetch_user_info(uid)
                if user_info:
                    results.append(user_info)

                if callback:
                    current_id = user_info.get("instagram_id", "") if user_info else ""
                    callback(len(results), count, current_id)

                time.sleep(random.uniform(delay * 0.5, delay * 1.5))

        except Exception as e:
            if callback:
                callback(-1, count, str(e))

        return results

    def get_followers(self, target_username: str, count: int = 50,
                      delay: float = 3.0, callback=None) -> list:
        """Get followers of a target user."""
        if not self.client:
            raise RuntimeError("\ub85c\uadf8\uc778\ub41c Instagram \ud074\ub77c\uc774\uc5b8\ud2b8\uac00 \uc5c6\uc2b5\ub2c8\ub2e4.")

        results = []
        try:
            user_id = self.client.user_id_from_username(target_username)
            followers = self.client.user_followers(user_id, amount=count)

            for i, (uid, user) in enumerate(followers.items()):
                user_info = self._fetch_user_info(str(uid))
                if user_info:
                    results.append(user_info)

                if callback:
                    callback(i + 1, count, user_info.get("instagram_id", "") if user_info else "")

                time.sleep(random.uniform(delay * 0.5, delay * 1.5))

        except Exception as e:
            if callback:
                callback(-1, count, str(e))

        return results

    def get_following(self, target_username: str, count: int = 50,
                      delay: float = 3.0, callback=None) -> list:
        """Get following list of a target user."""
        if not self.client:
            raise RuntimeError("\ub85c\uadf8\uc778\ub41c Instagram \ud074\ub77c\uc774\uc5b8\ud2b8\uac00 \uc5c6\uc2b5\ub2c8\ub2e4.")

        results = []
        try:
            user_id = self.client.user_id_from_username(target_username)
            following = self.client.user_following(user_id, amount=count)

            for i, (uid, user) in enumerate(following.items()):
                user_info = self._fetch_user_info(str(uid))
                if user_info:
                    results.append(user_info)

                if callback:
                    callback(i + 1, count, user_info.get("instagram_id", "") if user_info else "")

                time.sleep(random.uniform(delay * 0.5, delay * 1.5))

        except Exception as e:
            if callback:
                callback(-1, count, str(e))

        return results

    def _fetch_user_info(self, user_id: str) -> dict:
        """Fetch detailed user info."""
        try:
            info = self.client.user_info(user_id)
            return {
                "instagram_id": info.username,
                "nickname": info.username,
                "full_name": info.full_name or "",
                "bio": info.biography or "",
                "followers": info.follower_count,
                "following": info.following_count,
                "post_count": info.media_count,
                "category": info.category or "",
                "is_private": 1 if info.is_private else 0,
                "profile_pic_url": str(info.profile_pic_url) if info.profile_pic_url else "",
                "source_keyword": "",
                "reel1_views": 0,
                "reel2_views": 0,
                "reel3_views": 0,
                "reel4_views": 0,
                "reel5_views": 0,
            }
        except Exception:
            return None

    def send_dm(self, username: str, message: str) -> dict:
        """
        Send a direct message to a user.
        Returns: {"success": bool, "error": str}
        """
        if not self.client:
            return {"success": False, "error": "\ub85c\uadf8\uc778\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4."}

        try:
            user_id = self.client.user_id_from_username(username)
            self.client.direct_send(message, [user_id])
            return {"success": True, "error": ""}
        except UserNotFound:
            return {"success": False, "error": "\uc0ac\uc6a9\uc790\ub97c \ucc3e\uc744 \uc218 \uc5c6\uc2b5\ub2c8\ub2e4."}
        except LoginRequired:
            self.client = None
            return {"success": False, "error": "\ub85c\uadf8\uc778\uc774 \ub9cc\ub8cc\ub418\uc5c8\uc2b5\ub2c8\ub2e4."}
        except Exception as e:
            return {"success": False, "error": str(e)}


_clients: dict = {}


def get_client(account_id: int) -> InstagramClient:
    if account_id not in _clients:
        _clients[account_id] = InstagramClient()
        _clients[account_id].account_id = account_id
    return _clients[account_id]


def remove_client(account_id: int):
    if account_id in _clients:
        _clients[account_id].logout()
        del _clients[account_id]
