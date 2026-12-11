package com.boxlite;

import java.util.concurrent.atomic.AtomicLong;

/** Base class for files and folders. */
public abstract class Item {
    private static final AtomicLong IDS = new AtomicLong(1);

    private final long itemId;
    private final String name;
    private final String ownerId;
    private final Long parentId; // null for root folders

    protected Item(String name, String ownerId, Long parentId) {
        this.itemId = IDS.getAndIncrement();
        this.name = name;
        this.ownerId = ownerId;
        this.parentId = parentId;
    }

    public long getItemId() { return itemId; }
    public String getName() { return name; }
    public String getOwnerId() { return ownerId; }
    public Long getParentId() { return parentId; }
    public abstract boolean isFolder();
}
