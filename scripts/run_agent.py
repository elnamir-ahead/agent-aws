#!/usr/bin/env python3
"""
Run the Knowledge Agent interactively from the terminal.
Requires: AWS CLI configured, agent deployed via sam deploy.
"""
import argparse
import sys

import boto3


def get_stack_outputs(stack_name: str = "knowledge-agent", region: str = "us-east-1") -> dict:
    """Get AgentId and AgentAliasId from CloudFormation stack outputs."""
    cf = boto3.client("cloudformation", region_name=region)
    try:
        resp = cf.describe_stacks(StackName=stack_name)
        outputs = {o["OutputKey"]: o["OutputValue"] for o in resp["Stacks"][0]["Outputs"]}
        return outputs
    except Exception as e:
        print(f"Could not get stack outputs: {e}", file=sys.stderr)
        return {}


def invoke_agent(
    agent_id: str,
    agent_alias_id: str,
    session_id: str,
    input_text: str,
    region: str = "us-east-1",
) -> str:
    """Invoke the Bedrock agent and return the response text."""
    client = boto3.client("bedrock-agent-runtime", region_name=region)
    response = client.invoke_agent(
        agentId=agent_id,
        agentAliasId=agent_alias_id,
        sessionId=session_id,
        inputText=input_text,
    )
    output = []
    for event in response.get("completion", []):
        if "chunk" in event:
            chunk = event["chunk"]
            if "bytes" in chunk:
                output.append(chunk["bytes"].decode("utf-8"))
    return "".join(output)


def main():
    ap = argparse.ArgumentParser(description="Run the Knowledge Agent interactively")
    ap.add_argument("--agent-id", help="Bedrock Agent ID (default: from stack)")
    ap.add_argument("--agent-alias-id", help="Agent Alias ID (default: from stack)")
    ap.add_argument("--region", default="us-east-1", help="AWS region")
    ap.add_argument("--stack", default="knowledge-agent", help="CloudFormation stack name")
    ap.add_argument("--one-shot", "-1", metavar="PROMPT", help="Single prompt, then exit")
    args = ap.parse_args()

    outputs = get_stack_outputs(stack_name=args.stack, region=args.region)
    agent_id = args.agent_id or outputs.get("AgentId")
    raw_alias = args.agent_alias_id or outputs.get("AgentAliasId")
    # CloudFormation outputs AgentAliasId as "AgentId|AliasId"; API needs just AliasId
    if raw_alias and "|" in raw_alias:
        agent_alias_id = raw_alias.split("|")[-1]
    else:
        agent_alias_id = raw_alias

    if not agent_id or not agent_alias_id:
        print(
            "Error: AgentId and AgentAliasId required. Deploy first with 'sam deploy', "
            "or pass --agent-id and --agent-alias-id.",
            file=sys.stderr,
        )
        sys.exit(1)

    session_id = "run-agent-session-1"

    if args.one_shot:
        print("Thinking...")
        try:
            reply = invoke_agent(
                agent_id=agent_id,
                agent_alias_id=agent_alias_id,
                session_id=session_id,
                input_text=args.one_shot,
                region=args.region,
            )
            print(reply)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        return

    print("Knowledge Agent – type your question and press Enter. 'quit' to exit.\n")
    while True:
        try:
            prompt = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break
        if not prompt:
            continue
        if prompt.lower() in ("quit", "exit", "q"):
            print("Bye.")
            break
        print("Agent: ", end="", flush=True)
        try:
            reply = invoke_agent(
                agent_id=agent_id,
                agent_alias_id=agent_alias_id,
                session_id=session_id,
                input_text=prompt,
                region=args.region,
            )
            print(reply)
        except Exception as e:
            print(f"[Error: {e}]", file=sys.stderr)
        print()


if __name__ == "__main__":
    main()
