package com.boxlite;

import java.util.Map;

/**
 * Resolves the effective role a user has on an item.
 *
 * A user's role on an item is the strongest of:
 *   - OWNER if they own the item
 *   - any role granted directly on the item
 *   - any role granted on an ancestor folder (grants are inherited)
 */
public class PermissionChecker {
    private final Map<Long, Item> items;
    private final Map<Grant, Role> grants;

    public PermissionChecker(Map<Long, Item> items, Map<Grant, Role> grants) {
        this.items = items;
        this.grants = grants;
    }

    /** Returns the effective role, or null if the user has no access. */
    public Role effectiveRole(long itemId, String userId) {
        Item item = items.get(itemId);
        if (item.getOwnerId().equals(userId)) {
            return Role.OWNER;
        }
        Role best = grants.get(new Grant(itemId, userId));
        if (item.getParentId() != null) {
            Role inherited = grants.get(new Grant(item.getParentId(), userId));
            if (inherited != null && (best == null || inherited.ordinal() > best.ordinal())) {
                best = inherited;
            }
        }
        return best;
    }

    public boolean can(long itemId, String userId, Role needed) {
        Role role = effectiveRole(itemId, userId);
        return role != null && role.atLeast(needed);
    }
}
