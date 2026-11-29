"""
Application configuration module for InsightIQ.
Handles environment variables and application settings with simplified local architecture.
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    """Application settings loaded from environment variables."""
    
    # App Information
    APP_NAME: str = os.getenv("APP_NAME", "InsightIQ")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    
    # Database configuration (SQLite default)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./insightiq.db")
    
    # Unified LLM API Keys Pool (Render / Cloud environment variable)
    LLM_API_KEYS: Optional[str] = os.getenv("LLM_API_KEYS")

    # AI configuration - FreeLLMAPI Unified Router
    FREELLMAPI_KEY: Optional[str] = os.getenv("FREELLMAPI_KEY") or os.getenv("FREELLMAPI_API_KEY")
    FREELLMAPI_BASE_URL: str = os.getenv("FREELLMAPI_BASE_URL", "http://127.0.0.1:31415/v1")
    FREELLMAPI_MODEL: str = os.getenv("FREELLMAPI_MODEL", "llama-3.3-70b")

    # AI configuration (Gemini API Multi-Key Pool)
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    GEMINI_API_KEYS_RAW: Optional[str] = os.getenv("GEMINI_API_KEYS")

    # AI configuration (Groq)
    GROQ_API_KEY: Optional[str] = os.getenv("GROQ_API_KEY")

    # AI configuration (OpenRouter)
    OPENROUTER_API_KEY: Optional[str] = os.getenv("OPENROUTER_API_KEY")

    # AI configuration (NVIDIA NIM)
    NVIDIA_API_KEY: Optional[str] = os.getenv("NVIDIA_API_KEY")
    NVIDIA_API_KEYS_RAW: Optional[str] = os.getenv("NVIDIA_API_KEYS")
    NVIDIA_BASE_URL: str = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

    # AI configuration (Ollama)
    OLLAMA_API_KEY: Optional[str] = os.getenv("OLLAMA_API_KEY")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    @property
    def llm_api_keys_list(self) -> list:
        """Get all configured keys from LLM_API_KEYS as a list."""
        if not self.LLM_API_KEYS:
            return []
        return [k.strip() for k in self.LLM_API_KEYS.split(",") if k.strip()]

    @property
    def gemini_keys_list(self) -> list:
        """Get all configured Gemini API keys as a list."""
        keys = []
        if self.GEMINI_API_KEYS_RAW:
            keys.extend([k.strip() for k in self.GEMINI_API_KEYS_RAW.split(",") if k.strip()])
        # Also check indexed GEMINI_API_KEY_1..10
        for i in range(1, 11):
            val = os.getenv(f"GEMINI_API_KEY_{i}")
            if val and val.strip() and val.strip() not in keys:
                keys.append(val.strip())
        if self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip() not in keys:
            keys.insert(0, self.GEMINI_API_KEY.strip())
        return keys

    @property
    def nvidia_keys_list(self) -> list:
        """Get all configured NVIDIA NIM API keys as a list."""
        keys = []
        if self.NVIDIA_API_KEYS_RAW:
            keys.extend([k.strip() for k in self.NVIDIA_API_KEYS_RAW.split(",") if k.strip()])
        for i in range(1, 6):
            val = os.getenv(f"NVIDIA_API_KEY_{i}")
            if val and val.strip() and val.strip() not in keys:
                keys.append(val.strip())
        if self.NVIDIA_API_KEY and self.NVIDIA_API_KEY.strip() not in keys:
            keys.insert(0, self.NVIDIA_API_KEY.strip())
        return keys
    
    # Local Storage configuration
    STORAGE_TYPE: str = "local"
    STORAGE_BASE_PATH: str = os.getenv("STORAGE_BASE_PATH", "uploads")
    
    # File upload limits
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "25"))
    ALLOWED_FILE_EXTENSIONS: str = os.getenv("ALLOWED_FILE_EXTENSIONS", ".csv,.xlsx,.xls,.json")
    
    # Application settings
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    
    # CORS settings
    ALLOWED_ORIGINS: str = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173")
    
    @property
    def max_file_size_bytes(self) -> int:
        """Get max file size in bytes."""
        return self.MAX_FILE_SIZE_MB * 1024 * 1024
    
    @property
    def allowed_extensions_set(self) -> set:
        """Get allowed extensions as a set."""
        return {ext.strip() for ext in self.ALLOWED_FILE_EXTENSIONS.split(",")}
    
    @property
    def cors_origins_list(self) -> list:
        """Get CORS origins as a list."""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
    
    def get_storage_config(self) -> dict:
        """Get storage configuration dictionary."""
        return {
            "storage_type": "local",
            "base_path": self.STORAGE_BASE_PATH
        }

# Global settings instance
settings = Settings()

# Content type mappings for supported file extensions
CONTENT_TYPE_MAPPING = {
    '.csv': 'text/csv',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    '.xls': 'application/vnd.ms-excel',
    '.json': 'application/json'
}

def get_content_types() -> set:
    """Get allowed content types based on configured extensions."""
    return {CONTENT_TYPE_MAPPING.get(ext) for ext in settings.allowed_extensions_set 
            if ext in CONTENT_TYPE_MAPPING}
