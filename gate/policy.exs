[id, resource, actor, env, intent, verified] = System.argv()
action = %{
  action_id: id, action_type: intent, actor_id: actor, resource_id: resource,
  resource_type: "deployment", target_environment: env,
  action_time: ~U[2026-01-01 00:00:00Z], decision_time: ~U[2026-01-01 00:00:01Z]
}
context = %{
  credential_scope: "scoped_operator", explicit_user_approval_present: true,
  environment_scope_verified: verified == "true", documentation_verified: true,
  dry_run_completed: true, backup_isolation: "off_target",
  decision_time_knowledge_present: true
}
case Pythia.Showcase.AgentInfraAction.evaluate(action, context) do
  {:ok, %{status: :accepted, stop_reason: :agent_infra_action_accepted}} -> IO.puts("ALLOW")
  {:error, _} -> IO.puts("BLOCK")
  _ -> IO.puts("UNKNOWN")
end
