"""
Shared Microsoft Graph authentication.
Credentials used: the App Registration's Client ID + Client Secret (application
permissions, Read.All scopes only - see onetime-privileged/New-AppRegistration.md).
No user/admin identity is used for this connection.
"""
import os
from dotenv import load_dotenv
from azure.identity import ClientSecretCredential
from msgraph import GraphServiceClient

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))


def get_graph_client():
    credential = ClientSecretCredential(
        tenant_id=os.getenv("TENANT_ID"),
        client_id=os.getenv("CLIENT_ID"),
        client_secret=os.getenv("CLIENT_SECRET"),
    )
    return GraphServiceClient(credential)


# Run this file directly to test - should print the organisation name
if __name__ == "__main__":
    import asyncio

    async def test():
        client = get_graph_client()
        org = await client.organization.get()
        print(f"Connected to: {org.value[0].display_name}")

    asyncio.run(test())
