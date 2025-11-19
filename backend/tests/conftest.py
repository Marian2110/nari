"""
Global pytest configuration and fixtures for test database setup.

Uses testcontainers to provide an isolated PostgreSQL database with pgvector
extension for all tests.
"""
import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

from app.domain.entities.database import Base


# Global test container - shared across all tests in session
@pytest.fixture(scope="session")
def postgres_container():
    """
    Start a PostgreSQL container with pgvector extension for the entire test session.
    
    The container is shared across all tests to improve performance.
    """
    # Use pgvector-enabled PostgreSQL image
    postgres = PostgresContainer(
        image="pgvector/pgvector:pg16",
        driver="psycopg2"
    )

    postgres.start()

    # Wait for database to be ready and enable pgvector extension
    engine = create_engine(postgres.get_connection_url())
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
    engine.dispose()

    yield postgres

    # Cleanup: stop container after all tests
    postgres.stop()


@pytest.fixture(scope="session")
def test_database_url(postgres_container):
    """
    Provide the database URL for the test container.
    
    This fixture is session-scoped and provides the connection URL
    that will be used by all tests.
    """
    url = postgres_container.get_connection_url()
    print(f"\n🐘 Using testcontainer PostgreSQL: {url}")

    # CRITICAL: Patch the already-created SessionLocal to use testcontainer DB
    from app.domain.entities.database import SessionLocal
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    # Create new engine with testcontainer URL
    test_engine = create_engine(url, pool_pre_ping=True, echo=False)

    # Replace the SessionLocal class's bind engine
    SessionLocal.configure(bind=test_engine)

    print(f"✅ Patched SessionLocal to use testcontainer database")

    # Also set environment variable for any new connections
    os.environ["DATABASE_URL"] = url
    return url


@pytest.fixture(scope="function")
def db_engine(test_database_url):
    """
    Create a fresh database engine for each test function.
    
    This ensures that each test gets a clean slate with all tables created.
    """
    engine = create_engine(
        test_database_url,
        pool_pre_ping=True,
        echo=False
    )

    # Create all tables
    Base.metadata.create_all(bind=engine)

    yield engine

    # Cleanup: drop all tables after test
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    """
    Provide a database session for each test function.
    
    The session is rolled back after each test to ensure isolation.
    """
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = SessionLocal()

    yield session

    # Cleanup: rollback any changes and close session
    session.rollback()
    session.close()


@pytest.fixture(scope="function")
def clean_database(db_engine):
    """
    Ensure a completely clean database state for tests that need it.
    
    This fixture truncates all tables between tests.
    """
    # Tables are already created by db_engine fixture
    yield

    # Truncate all tables
    with db_engine.connect() as conn:
        conn.execute(text("TRUNCATE TABLE chat_messages CASCADE"))
        conn.execute(text("TRUNCATE TABLE chat_sessions CASCADE"))
        conn.commit()
