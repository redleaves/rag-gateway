"""RAGFlow File Management（文件管理）— 11 个接口

POST   /file/upload          → upload_file
POST   /file                 → create_file_or_folder
GET    /file                 → list_files
GET    /file/root_folder     → get_root_folder
GET    /file/parent/{file_id}  → get_parent_folder
GET    /file/all_parent/{file_id} → get_all_parent_folders
DELETE /file                 → delete_files
PUT    /file/{file_id}/rename → rename_file
GET    /file/{file_id}       → download_file
PUT    /file                 → move_files
POST   /file/convert         → convert_files_to_documents
"""

import os
from typing import Any, Dict, List, Optional

from rag_gateway.backends.ragflow.client import RAGFlowHTTPClient
from rag_gateway.models import FileInfo, FileListResponse, PageInfo


class FileAPI:
    """文件管理封装"""

    def __init__(self, http: RAGFlowHTTPClient):
        self._http = http

    async def upload(
        self,
        file_path: str,
        *,
        parent_id: Optional[str] = None,
    ) -> FileInfo:
        filename = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            content = f.read()
        files = [("file", (filename, content))]
        params = {}
        if parent_id:
            params["parent_id"] = parent_id

        result = await self._http.request(
            "POST", "/file/upload",
            files=files, params=params, content_type=None,
        )
        return _parse_file(result.get("data", {}))

    async def create(
        self,
        name: str,
        *,
        parent_id: Optional[str] = None,
        file_type: str = "folder",
    ) -> FileInfo:
        payload: Dict[str, Any] = {"name": name, "type": file_type}
        if parent_id:
            payload["parent_id"] = parent_id
        result = await self._http.post("/file", json_data=payload)
        return _parse_file(result.get("data", {}))

    async def list(
        self,
        *,
        parent_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 30,
        orderby: str = "create_time",
        desc: bool = True,
        name: Optional[str] = None,
    ) -> FileListResponse:
        params: Dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "orderby": orderby,
            "desc": desc,
        }
        if parent_id:
            params["parent_id"] = parent_id
        if name:
            params["name"] = name

        result = await self._http.get("/file", params=params)
        data = result.get("data", {})

        if isinstance(data, dict):
            files_raw = data.get("files", [])
            total = data.get("total", len(files_raw))
        elif isinstance(data, list):
            files_raw = data
            total = len(data)
        else:
            files_raw = []
            total = 0

        return FileListResponse(
            files=[_parse_file(f) for f in files_raw],
            page_info=PageInfo(total=total, page=page, page_size=page_size),
        )

    async def get_root_folder(self) -> FileInfo:
        result = await self._http.get("/file/root_folder")
        return _parse_file(result.get("data", {}))

    async def get_parent_folder(self, file_id: str) -> FileInfo:
        result = await self._http.get(f"/file/parent/{file_id}")
        return _parse_file(result.get("data", {}))

    async def get_all_parent_folders(self, file_id: str) -> List[FileInfo]:
        result = await self._http.get(f"/file/all_parent/{file_id}")
        data = result.get("data", [])
        return [_parse_file(f) for f in data] if isinstance(data, list) else []

    async def delete(self, file_ids: List[str]) -> None:
        await self._http.delete("/file", json_data={"ids": file_ids})

    async def rename(self, file_id: str, new_name: str) -> FileInfo:
        result = await self._http.put(
            f"/file/{file_id}/rename",
            json_data={"name": new_name},
        )
        return _parse_file(result.get("data", {}))

    async def download(self, file_id: str) -> bytes:
        return await self._http.request_raw("GET", f"/file/{file_id}")

    async def move(self, file_ids: List[str], target_parent_id: str) -> None:
        await self._http.put(
            "/file",
            json_data={"file_ids": file_ids, "parent_id": target_parent_id},
        )

    async def convert_to_documents(
        self,
        file_ids: List[str],
        dataset_ids: List[str],
    ) -> List[Dict[str, Any]]:
        result = await self._http.post(
            "/file/convert",
            json_data={"file_ids": file_ids, "kb_ids": dataset_ids},
        )
        data = result.get("data", [])
        return data if isinstance(data, list) else []


def _parse_file(data: Any) -> FileInfo:
    if not isinstance(data, dict):
        data = {}
    return FileInfo(
        id=data.get("id", ""),
        name=data.get("name", ""),
        parent_id=data.get("parent_id"),
        type=data.get("type"),
        size=data.get("size", 0),
        location=data.get("location"),
        created_at=data.get("create_time"),
    )
