"""用户管理接口封装（/system/user）。"""


class UserApi:

    PATH = "/system/user"

    def __init__(self, client):
        self.c = client

    def list(self, params=None, headers=None, with_token=True):
        return self.c.get(
            f"{self.PATH}/list",
            params=params,
            headers=headers,
            with_token=with_token
        )

    def get(self, user_id, **kw):
        return self.c.get(f"{self.PATH}/{user_id}", **kw)

    def add(self, payload, **kw):
        return self.c.post(self.PATH, json=payload, **kw)

    def edit(self, payload, **kw):
        return self.c.put(self.PATH, json=payload, **kw)

    def delete(self, user_id, **kw):
        return self.c.delete(f"{self.PATH}/{user_id}", **kw)
