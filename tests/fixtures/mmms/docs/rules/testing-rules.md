Before handing off a completed user-facing slice, finish the local verification environment in this order:

1. stop all local Docker containers;
2. run `docker system prune` to remove unused Docker state;
3. recreate the local development stack from the finished source, including a rebuilt web image;
4. apply committed migrations, bootstrap the configured development parents, and seed canonical categories; and
5. populate only deterministic, slice-relevant local development data and verify the relevant journey in the recreated web image.

This is in addition to the normal unit, integration, E2E, migration, and build gates. Confirm the Docker target is local development before stopping or pruning anything; never run this procedure against production, a NAS deployment, or an unverified environment.

