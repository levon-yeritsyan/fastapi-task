from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@db:5432/tasks_db"

    # RabbitMQ
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    queue_name: str = "tasks_queue"

    # Worker
    min_processing_time: int = 2
    max_processing_time: int = 5

    class Config:
        env_file = ".env"


settings = Settings()
