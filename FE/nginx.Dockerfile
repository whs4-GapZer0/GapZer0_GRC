# Current stable line (1.30), pinned by digest so a tag move cannot change the
# public proxy without a reviewed commit.  1.27 reached end of life.
# Update: look up the stable-alpine digest, change both the tag and the digest.
FROM nginx:1.30.5-alpine@sha256:0985e772fb9f729e6fa0980da05fca5d9c468e870eed43071545afa9d2e27d94

COPY nginx.conf /etc/nginx/conf.d/default.conf
