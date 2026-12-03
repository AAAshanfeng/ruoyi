"""角色管理接口封装（/system/role）。"""


class RoleApi:

    PATH = "/system/role"

    def __init__(self, client):
        self.c = client

    def list(self, params=None, **kw):
        return self.c.get(f"{self.PATH}/list", params=params, **kw)

    def get(self, role_id, **kw):
        return self.c.get(f"{self.PATH}/{role_id}", **kw)

    def add(self, payload, **kw):
        return self.c.post(self.PATH, json=payload, **kw)

    def edit(self, payload, **kw):
        return self.c.put(self.PATH, json=payload, **kw)

    def delete(self, role_id, **kw):
        return self.c.delete(f"{self.PATH}/{role_id}", **kw)

    def change_status(self, payload, **kw):
        return self.c.put(f"{self.PATH}/changeStatus", json=payload, **kw)

    def data_scope(self, payload, **kw):
        return self.c.put(f"{self.PATH}/dataScope", json=payload, **kw)

    # ---- 分配用户 ----
    def allocated_list(self, params=None, **kw):
        return self.c.get(f"{self.PATH}/authUser/allocatedList", params=params, **kw)

    def select_all(self, role_id, user_ids, **kw):
        return self.c.put(
            f"{self.PATH}/authUser/selectAll",
            params={"roleId": role_id, "userIds": user_ids},
            **kw
        )

    def cancel(self, payload, **kw):
        return self.c.put(f"{self.PATH}/authUser/cancel", json=payload, **kw)
