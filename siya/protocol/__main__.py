"""SIYA JSON-RPC Protocol - Main Entry Point."""

import sys
import os

# Ensure SIYA_DIR is set for config
if 'SIYA_DIR' not in os.environ:
    os.environ['SIYA_DIR'] = os.path.expanduser('~/.config/siya')

from .server import create_server
from .events import ProtocolEventEmitter
from .services import create_service_initializer, register_all_methods


def main():
    """Main entry point for `siya --protocol jsonrpc`."""
    # Create event emitter
    event_emitter = ProtocolEventEmitter()

    # Create server with service initializer
    service_initializer = create_service_initializer(event_emitter)
    server = create_server(
        service_initializer=service_initializer,
        stdin=sys.stdin,
        stdout=sys.stdout,
        stderr=sys.stderr
    )

    # Register all method handlers
    register_all_methods(server, event_emitter)

    # Run server
    server.run()


if __name__ == "__main__":
    main()