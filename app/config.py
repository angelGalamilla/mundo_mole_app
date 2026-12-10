from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    verify_token: str = "cambia-este-token"
    owner_phone: str = ""
    admin_user: str = "admin"
    admin_password: str = "cambia-esta-clave"
    database_url: str = "sqlite:///./mole.db"
    datos_transferencia: str = "CLABE: (pendiente)"


settings = Settings()
