"""SIYA - Personal AI Assistant for macOS."""

import sys
import os


def main():
    """Main entry point for `python -m siya` or `siya` command."""
    if len(sys.argv) < 2:
        print("Usage: siya <command> [args...]")
        print("Commands:")
        print("  --protocol jsonrpc    Start JSON-RPC 2.0 protocol server")
        print("  --help                Show this help")
        return 1

    command = sys.argv[1]

    if command == "--protocol":
        if len(sys.argv) < 3 or sys.argv[2] != "jsonrpc":
            print("Usage: siya --protocol jsonrpc")
            return 1
        # Import and run protocol server
        from siya.protocol.__main__ import main as protocol_main
        return protocol_main()

    elif command == "--help":
        print("Usage: siya <command> [args...]")
        print("Commands:")
        print("  --protocol jsonrpc    Start JSON-RPC 2.0 protocol server")
        print("  --help                Show this help")
        return 0

    else:
        print(f"Unknown command: {command}")
        print("Run 'siya --help' for usage")
        return 1


if __name__ == "__main__":
    sys.exit(main())