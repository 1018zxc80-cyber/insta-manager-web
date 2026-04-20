import argparse

import auth
import database as db


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    db.init_db()
    user = db.get_web_user_by_username(args.username)
    if not user:
        print(f"사용자를 찾을 수 없습니다: {args.username}")
        return

    db.update_web_user_password(user["id"], auth.hash_password(args.password))
    print(f"비밀번호 변경 완료: {args.username}")


if __name__ == "__main__":
    main()
