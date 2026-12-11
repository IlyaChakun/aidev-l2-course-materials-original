package com.boxlite;

import java.util.HashMap;
import java.util.Map;

public class Folder extends Item {
    private final Map<String, Long> children = new HashMap<>(); // name -> item id

    public Folder(String name, String ownerId, Long parentId) {
        super(name, ownerId, parentId);
    }

    public Map<String, Long> getChildren() { return children; }

    @Override
    public boolean isFolder() { return true; }
}
