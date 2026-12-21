from sqlalchemy import text

from database.connection import engine

if __name__ == "__main__":
    try:

        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT 1")
            )

            print(
                "Database connection successful:",
                result.scalar()
            )


    except Exception as e:

        print(
            "Database connection failed:",
            e
        )
