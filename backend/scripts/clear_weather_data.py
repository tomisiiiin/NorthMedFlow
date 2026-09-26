import os

from dotenv import load_dotenv
from supabase import create_client


load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY,
)


def main():
    """Delete existing weather observations."""

    response = (
        supabase
        .table("weather_observations")
        .delete()
        .neq("id", "00000000-0000-0000-0000-000000000000")
        .execute()
    )

    print("Existing weather data cleared successfully.")


if __name__ == "__main__":
    main()