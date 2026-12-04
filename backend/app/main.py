from fastapi import FastAPI

app = FastAPI(
    title="AI Presentation Studio API",
    version="0.1.0",
    description="Local backend API for AI Presentation Studio.",
)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai-presentation-studio-api"}
