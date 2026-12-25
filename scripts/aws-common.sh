#!/usr/bin/env bash
# Shared helpers for the AWS scripts. Source it; do not execute it.

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

# Prints a saved Terraform plan in full, followed by its summary line, so the
# operator approves exactly what they have seen.
show_plan() {
    local planfile="$1"
    echo
    echo "============================================================"
    terraform show -no-color "$planfile"
    echo "============================================================"
    echo "Summary: $(terraform show -no-color "$planfile" | grep -E '^(Plan:|No changes)' | tail -n 1)"
}

# One versioned tag shared by every image and by Terraform
# (fastapi_image_tag, springboot_image_tag, frontend_image_tag).
# IMAGE_TAG wins; otherwise it comes from git and the tree must be clean so
# the tag identifies the exact content that was built. "latest" is refused:
# production ECR repositories are immutable and a floating tag defeats that.
resolve_image_tag() {
    local root="$1"
    if [[ -n "${IMAGE_TAG:-}" ]]; then
        [[ "$IMAGE_TAG" != "latest" ]] || fail "IMAGE_TAG must be a versioned tag, not 'latest'."
        printf '%s' "$IMAGE_TAG"
        return
    fi
    if [[ -n "$(git -C "$root" status --porcelain --untracked-files=no)" ]]; then
        fail "the working tree has uncommitted changes. Commit them or set IMAGE_TAG explicitly (for example IMAGE_TAG=v1.0.0)."
    fi
    git -C "$root" describe --tags --always
}
