package com.boxlite;

/** Collaboration roles, ordered by power. */
public enum Role {
    VIEWER, EDITOR, OWNER;

    public boolean atLeast(Role other) {
        return this.ordinal() >= other.ordinal();
    }
}
