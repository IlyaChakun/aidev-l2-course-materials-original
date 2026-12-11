package com.boxlite;

import java.util.ArrayList;
import java.util.List;

public class BoxFile extends Item {
    private final List<FileVersion> versions = new ArrayList<>();

    public BoxFile(String name, String ownerId, Long parentId, FileVersion first) {
        super(name, ownerId, parentId);
        versions.add(first);
    }

    public List<FileVersion> getVersions() { return versions; }

    public FileVersion current() { return versions.get(versions.size() - 1); }

    public int size() { return current().size(); }

    @Override
    public boolean isFolder() { return false; }
}
