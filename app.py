"""Start the interactive policy assistant."""

from dotenv import load_dotenv

from policy_assistant.cli import main


if __name__ == "__main__":
    load_dotenv()
    main()
