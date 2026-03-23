import os
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    PromptAgentDefinition,
    A2APreviewTool,
)

load_dotenv()

endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]

with (
    DefaultAzureCredential() as credential,
    AIProjectClient(endpoint=endpoint, credential=credential) as project_client,
    project_client.get_openai_client() as openai_client,
):
    
    print("Connected to project.")
    
    # Verify A2A connection exists
    connection_name = os.environ.get("A2A_PROJECT_CONNECTION_NAME")
    if connection_name:
        try:
            conn = project_client.connections.get(connection_name)
            print(f"A2A connection verified: {conn.name}")
        except Exception as e:
            print(f"A2A connection '{connection_name}' not found: {e}")
    else:
        # List available connections to help find the right one
        print("A2A_PROJECT_CONNECTION_NAME not set. Available connections:")
        for conn in project_client.connections.list():
            print(f"  - {conn.name}")

    a2a_connection = project_client.connections.get(
        os.environ["A2A_PROJECT_CONNECTION_NAME"],
    )

    tool = A2APreviewTool(
        project_connection_id=a2a_connection.id,
    )

    agent = project_client.agents.create_version(
        agent_name="MyAgent",
        definition=PromptAgentDefinition(
            model=os.environ["FOUNDRY_MODEL_DEPLOYMENT_NAME"],
            instructions="You are a helpful assistant.",
            tools=[tool],
        ),
    )
    print(f"Agent created (id: {agent.id}, name: {agent.name}, version: {agent.version})")

    user_input = "Using a2a-copilot-studio, what is the latest market information on Microsoft stock?" #input("Enter your question (e.g., 'What can the secondary agent do?'): \n")
    print(f"\nSending user input to agent: {user_input}\n")
    stream_response = openai_client.responses.create(
        stream=True,
        tool_choice="required",
        input=user_input,
        extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
    )

    try:
        for event in stream_response:
            
            if event.type == "response.created":
                print(f"-----{event.type}-----")
                print(f"Follow-up response created with ID: {event.response.id}")
            elif event.type == "response.output_text.delta":
                #print(f"Delta: {event.delta}")
                pass
            elif event.type == "response.text.done":
                print(f"-----{event.type}-----")
                print(f"\nFollow-up response done!")
            elif event.type == "response.output_item.done":
                print(f"-----{event.type}-----")
                item = event.item
                if item.type == "remote_function_call":
                    print(f"Call ID: {getattr(item, 'call_id')}")
                    print(f"Label: {getattr(item, 'label')}")
            elif event.type == "response.completed":
                print(f"-----{event.type}-----")
                print(f"\nFollow-up completed!")
                print(f"Full response: {event.response.output_text}")
            elif event.type == "response.oauth_consent_requested":
                print(f"-----{event.type}-----")
                print(f"OAuth consent requested for connection {event.server_label}: {event.consent_link}")
            elif event.type == "response.output_item.added":
                print(f"-----{event.type}-----")
                print(f"Output item added: {event.item.type} | {event}")
            elif event.type == "response.content_part.added":
                print(f"-----{event.type}-----")
                print(f"Content part added: {event.part}")
            elif event.type == "response.output_text.done":
                print(f"-----{event.type}-----")
                print(f"Response text completed: {event}")
            
            else:
                print(f"Unknown event type: {event.type}")
    except Exception as e:
        print(f"Error during streaming response: {e}")
    finally:
        print("\nCleaning up...")
        project_client.agents.delete_version(agent_name=agent.name, agent_version=agent.version)
        print("Agent deleted")