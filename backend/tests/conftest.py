import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

# Add parent directory to sys.path to allow imports from app
backend_dir = Path(__file__).parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.models.database import Base


@pytest.fixture(scope="session")
def postgres_container():
    """
    Create a PostgreSQL test container for the test session.
    This container will be shared across all tests in the session.
    """
    with PostgresContainer(
            "postgres:15-alpine",
            username="test_user",
            password="test_password",
            dbname="test_db"
    ) as postgres:
        yield postgres


@pytest.fixture(scope="session")
def test_database_url(postgres_container):
    """
    Get the database URL for the test PostgreSQL container.
    """
    return postgres_container.get_connection_url()


@pytest.fixture(scope="session")
def test_engine(test_database_url):
    """
    Create a SQLAlchemy engine for the test database.
    """
    engine = create_engine(
        test_database_url,
        pool_pre_ping=True,
        echo=False  # Set to True for SQL debugging
    )

    # Create all tables
    Base.metadata.create_all(bind=engine)

    yield engine

    # Cleanup after all tests
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def test_db_session(test_engine):
    """
    Create a database session for a single test.
    This session is rolled back after each test to ensure test isolation.
    """
    # Create a connection
    connection = test_engine.connect()

    # Begin a transaction
    transaction = connection.begin()

    # Create a session bound to the connection
    TestSession = sessionmaker(bind=connection)
    session = TestSession()

    yield session

    # Rollback the transaction and close the session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def override_get_db(test_db_session):
    """
    Override the get_db dependency to use the test database session.
    """

    def _get_test_db():
        yield test_db_session

    return _get_test_db


@pytest.fixture(scope="session")
def temp_files_dir():
    """
    Provide a dedicated directory for temporary test files.
    Files saved here are kept permanently and ignored by git.
    """
    temp_dir = Path(__file__).parent / "temp_files"
    temp_dir.mkdir(exist_ok=True)
    return temp_dir
