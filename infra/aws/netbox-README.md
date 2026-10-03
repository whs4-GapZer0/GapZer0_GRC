# NetBox internal deployment

`netbox.yml` creates a separate, internal-only NetBox service for the GapZer0
network baseline connector. It deliberately does **not** alter `bootstrap.yml`,
the public GapZer0 web host, or its database.

## Topology

```text
GapZer0 web SG -- HTTPS/443 --> NetBox EC2 (private subnet A)
                                      |-- NetBox 4.7 container
                                      |-- NetBox RQ worker container
                                      |-- local Valkey cache/task container
                                      `-- Nginx TLS proxy
                                                |
                                                `-- PostgreSQL RDS (private subnets A/B)

NetBox EC2 -- HTTPS via one NAT --> SSM, Secrets Manager, image registries
```

The service has no public IP and no SSH ingress. Administration is through SSM.
The only inbound rule is TCP/443 from the supplied existing GapZer0 web security
group. PostgreSQL accepts TCP/5432 only from the NetBox instance SG.

## Required inputs and preflight

Before creating the stack, identify—not create—the existing default VPC, a
public subnet in that VPC for the NAT gateway, and the GapZer0 web runtime SG.
Supply the VPC's existing IPv4 CIDR and choose two unused CIDRs within it.
Verify that VPC DNS support and DNS hostnames are enabled; the private hosted
zone cannot help callers otherwise.

Create a **protected existing** Secrets Manager secret for TLS before deploying.
Its JSON value must contain exactly these non-empty string keys (additional keys
are ignored):

```json
{
  "certificate": "-----BEGIN CERTIFICATE-----\\n...",
  "private_key": "-----BEGIN PRIVATE KEY-----\\n...",
  "ca_chain": "-----BEGIN CERTIFICATE-----\\n..."
}
```

The certificate must include `netbox.gapzero.internal` as a DNS SAN. Use a
private CA whose root/intermediate is trusted by the GapZer0 web runtime. Do not
turn off TLS verification in the connector. The `NETBOX_API_URL` must be
`https://netbox.gapzero.internal`, and the connector’s custom CA bundle must be
the same trust chain used to issue this certificate. This template intentionally
does not configure that application-side CA path or modify backend code.

The stack creates and protects two other secrets: its generated NetBox Django
secret (retained on deletion/replacement), and an RDS-managed database secret.
The EC2 role can read only those three exact secret ARNs. If the supplied TLS
secret uses a customer-managed KMS key, grant this EC2 role `kms:Decrypt` in the
key policy before launch; do not broaden its Secrets Manager policy.

## Deploy and validate

Use the AWS account/region that owns the default VPC (currently Seoul for the
MVP). First validate without creating resources:

```bash
aws cloudformation validate-template --template-body file://infra/aws/netbox.yml --region ap-northeast-2
```

Then create a change set and inspect it before execution. Supply all existing
resource IDs and the TLS secret ARN as parameters; no account-specific ID is
embedded in the template.

```bash
aws cloudformation create-change-set \
  --stack-name gapzero-netbox \
  --change-set-name initial \
  --change-set-type CREATE \
  --template-body file://infra/aws/netbox.yml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameters \
    ParameterKey=VpcId,ParameterValue=vpc-... \
    ParameterKey=VpcCidr,ParameterValue=172.31.0.0/16 \
    ParameterKey=NatGatewayPublicSubnetId,ParameterValue=subnet-... \
    ParameterKey=GapZeroWebSecurityGroupId,ParameterValue=sg-... \
    ParameterKey=NetBoxTlsSecretArn,ParameterValue=arn:aws:secretsmanager:ap-northeast-2:ACCOUNT:secret:...
```

The first host boot installs Docker, retrieves secrets through its instance
role, and starts the fixed NetBox image plus worker, two password-protected
local Valkey containers (queue and cache), and Nginx.
The script is repeatable for a replacement host; it neither exposes passwords in
CloudFormation parameters nor writes them to the template.

After CloudFormation reports success, use SSM to check that all four containers
are healthy, browse `https://netbox.gapzero.internal` from the GapZer0 web host,
and create a least-privilege NetBox API token and the approved Config Context.
Store the URL, token, and context ID in GapZer0’s existing connector secret.

## Operating limits

- A single NAT gateway has an hourly and data-processing charge. It is selected
  deliberately for a small internal service; use two NAT gateways only when
  multi-AZ egress availability is an approved requirement.
- This design uses one EC2 host and single-AZ RDS, so it is not HA. RDS has
  encryption, seven-day backups, deletion protection, and snapshots on delete
  or replacement. Add Multi-AZ and an ASG only after recovery targets are set.
- The `NetBoxImage` parameter only accepts a fixed NetBox `v4.7` plus
  netbox-docker support release tag (for example, `v4.7-5.1.1`), which is the
  image form upstream recommends for production. Update it through a reviewed
  change set after testing the target patch image.
- The RDS deletion protection intentionally prevents casual stack deletion. A
  retirement runbook must take a final snapshot, explicitly disable deletion
  protection, and separately decide whether the retained Django secret remains
  needed.
