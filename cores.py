from fastapi.middleware.cors import CORSMiddleware


def register_cores(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 或指定域名列表
        allow_methods=["*"],
        allow_headers=["*"],
    )
