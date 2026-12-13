"""交互式创建后台管理员。"""

from getpass import getpass
import sqlite3

from pydantic import ValidationError

from app.auth import Credentials, hash_password
from app.storage import database, init_database


def main():
    username = input("管理员用户名：")
    password = getpass("管理员密码（12–128 个字符）：")
    if password != getpass("再次输入密码："):
        raise SystemExit("两次输入的密码不一致。")
    try:
        credentials = Credentials(username=username, password=password)
    except ValidationError:
        raise SystemExit("请使用 3–32 个字母、汉字、数字、下划线或连字符，以及 12–128 个字符的密码。")

    init_database()
    try:
        with database() as connection:
            connection.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'admin')",
                (credentials.username, hash_password(credentials.password.get_secret_value())),
            )
    except sqlite3.IntegrityError:
        raise SystemExit("用户名已被使用，请换一个用户名。")
    print(f"管理员 {credentials.username} 已创建。")


if __name__ == "__main__":
    main()
