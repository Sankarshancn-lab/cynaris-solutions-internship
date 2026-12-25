# Stakeholder Performance

From the Week 11 directory run the external M3 installer using the Week 11 interpreter.
The initial run requires Docker Desktop in Linux mode and internet access for missing
images and the database driver. It checks C drive space before pulls and uses local
image digests recorded in .runtime/bi/studio.env. Keep this private file for restarts.
Credentials are local to this deployment. Anyone with Docker administrator access
may inspect them. Use this stack only on a trusted laptop for the internship demo.

Open the dashboard URL printed by the installer. Use the studio account and the
ADMIN_PASSWORD entry in the private environment file. Keep screenshots clear of secrets.
Select one region, apply the filter and check revenue against the matching I02 row
in evidence.csv. Clear the filter, verify that totals return and capture both views.
Repeat for category and segment. Saved chart API checks do not test browser interactions.

The database has no published host port. Pseudonymous order and customer keys preserve
distinct counts within filters. Gross loss sums negative line amounts as positive values.
Superset uses the analyst account to query retail_performance and a separate metadata
database for saved work. Do not edit generated charts before validation. Preserve the
PostgreSQL volume and credentials together. The installer refreshes only the generated
reporting table from the hash-verified CSV in one transaction.

To stop or resume only the Week 11 services, run these Windows CMD commands from week-11.

```cmd
for /f "tokens=2 delims==" %P in ('findstr /b "PROJECT=" .runtime\bi\studio.env') do docker --host npipe:////./pipe/docker_engine compose --env-file .runtime\bi\studio.env -p %P -f infrastructure\compose.yaml stop superset warehouse
for /f "tokens=2 delims==" %P in ('findstr /b "PROJECT=" .runtime\bi\studio.env') do docker --host npipe:////./pipe/docker_engine compose --env-file .runtime\bi\studio.env -p %P -f infrastructure\compose.yaml up -d warehouse superset
```
