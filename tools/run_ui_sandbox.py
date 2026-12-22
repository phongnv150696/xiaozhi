"""Run an isolated backend for manual UI testing, using the configured gateway."""
import argparse
import secrets

from simulate_local import ROOT, SIM_ADMIN_PASSWORD, SandboxBackend, prepare_sandbox, read_env_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5001)
    parser.add_argument("--real-docs", action="store_true")
    args = parser.parse_args()
    real = read_env_file(ROOT / ".env")
    if not real.get("FREELLMAPI_KEY"):
        raise SystemExit("Missing FREELLMAPI_KEY in project configuration")
    sandbox = prepare_sandbox(args.real_docs)
    backend = SandboxBackend(sandbox, sandbox / "backend.log")
    backend.write_env({
        "API_PORT": str(args.port), "API_HOST": "127.0.0.1",
        "FLASK_DEBUG": "false", "CORS_ALLOWED_ORIGINS": "http://127.0.0.1:3000,http://localhost:3000",
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "ADMIN_INITIAL_PASSWORD": SIM_ADMIN_PASSWORD,
        "LLM_PRIMARY": "freellmapi", "RAG_MODE": "true", "VECTOR_BACKEND": "sqlite",
        "FREELLMAPI_URL": real.get("FREELLMAPI_URL", "http://127.0.0.1:3001/v1"),
        "FREELLMAPI_KEY": real["FREELLMAPI_KEY"],
        "FREELLMAPI_MODEL": real.get("FREELLMAPI_MODEL", "auto"),
        "FREELLMAPI_EMBEDDING_MODEL": real.get("FREELLMAPI_EMBEDDING_MODEL", "gemini-embedding-001"),
        "CHROMA_PATH": "demo-rag-chroma",
        "LIGHT_VECTOR_DB_PATH": "demo-rag-chroma/light_rag.sqlite3",
    })
    print(f"UI sandbox retained at: {sandbox}", flush=True)
    try:
        backend.start(args.port)
        print(f"Backend ready: http://127.0.0.1:{args.port}", flush=True)
        backend.proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        backend.stop()


if __name__ == "__main__":
    main()
