# Deployment style

## When to use

A repository produces something deployable.

## Approach

Compare a static artifact on a simple host, an immutable container, and a declarative cluster deployment. State rollback and who operates each.

## When not to use

Do not choose Kubernetes for a simple site solely because it is available in the stack catalogue.

## Cost

Simple hosting has low operator cost; containers add a registry; clusters add upgrades, networking and recovery work.

## Exit cost

Static files move cheaply; image packaging is portable; cluster-specific APIs create migration work.

## Limits

No cluster, domain, GitOps controller or log backend is selected.

This is an option. The owner selects it only through an ADR.
