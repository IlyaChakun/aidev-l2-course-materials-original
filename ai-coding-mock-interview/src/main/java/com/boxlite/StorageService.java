package com.boxlite;

import com.boxlite.Errors.ConflictException;
import com.boxlite.Errors.NotFoundException;
import com.boxlite.Errors.PermissionDeniedException;
import com.boxlite.Errors.QuotaExceededException;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** In-memory storage service. Every user gets their own root folder. */
public class StorageService {
    final Map<String, User> users = new HashMap<>();
    final Map<Long, Item> items = new HashMap<>();
    final Map<String, Long> roots = new HashMap<>();
    final Map<Grant, Role> grants = new HashMap<>();
    private final PermissionChecker perms = new PermissionChecker(items, grants);

    // ------------------------------------------------------------------ users
    public User createUser(String userId, long quotaBytes) {
        if (users.containsKey(userId)) {
            throw new ConflictException("user exists: " + userId);
        }
        User user = new User(userId, quotaBytes);
        users.put(userId, user);
        Folder root = new Folder("", userId, null);
        items.put(root.getItemId(), root);
        roots.put(userId, root.getItemId());
        return user;
    }

    public User getUser(String userId) {
        User u = users.get(userId);
        if (u == null) throw new NotFoundException("user " + userId);
        return u;
    }

    public long rootOf(String userId) {
        return roots.get(userId);
    }

    // ---------------------------------------------------------------- lookups
    private Item get(long itemId) {
        Item item = items.get(itemId);
        if (item == null) throw new NotFoundException("item " + itemId);
        return item;
    }

    private Item require(long itemId, String userId, Role role) {
        Item item = get(itemId);
        if (!perms.can(itemId, userId, role)) {
            throw new PermissionDeniedException(userId + " needs " + role + " on " + itemId);
        }
        return item;
    }

    private Folder requireFolder(long itemId, String userId, Role role) {
        Item item = require(itemId, userId, role);
        if (!(item instanceof Folder f)) throw new ConflictException("not a folder");
        return f;
    }

    private BoxFile requireFile(long itemId, String userId, Role role) {
        Item item = require(itemId, userId, role);
        if (!(item instanceof BoxFile f)) throw new ConflictException("not a file");
        return f;
    }

    /** Resolve a path inside the user's own root to an item id. */
    public long resolve(String userId, String path) {
        Item current = get(roots.get(userId));
        for (String part : Paths.split(path)) {
            if (!(current instanceof Folder folder) || !folder.getChildren().containsKey(part)) {
                throw new NotFoundException(path);
            }
            current = get(folder.getChildren().get(part));
        }
        return current.getItemId();
    }

    // ----------------------------------------------------------------- create
    private void addChild(Folder parent, Item item) {
        if (parent.getChildren().containsKey(item.getName())) {
            throw new ConflictException("'" + item.getName() + "' already exists in folder " + parent.getItemId());
        }
        parent.getChildren().put(item.getName(), item.getItemId());
        items.put(item.getItemId(), item);
    }

    public long createFolder(String userId, long parentId, String name) {
        Folder parent = requireFolder(parentId, userId, Role.EDITOR);
        Folder folder = new Folder(name, parent.getOwnerId(), parentId);
        addChild(parent, folder);
        return folder.getItemId();
    }

    /** Upload a new file. Storage is charged to the owner of the folder. */
    public long upload(String userId, long parentId, String name, byte[] content) {
        Folder parent = requireFolder(parentId, userId, Role.EDITOR);
        User owner = users.get(parent.getOwnerId());
        charge(owner, content.length);
        BoxFile f = new BoxFile(name, owner.getUserId(), parentId, new FileVersion(1, content, userId));
        addChild(parent, f);
        return f.getItemId();
    }

    public int uploadNewVersion(String userId, long fileId, byte[] content) {
        BoxFile f = requireFile(fileId, userId, Role.EDITOR);
        User owner = users.get(f.getOwnerId());
        charge(owner, content.length);
        FileVersion v = new FileVersion(f.current().version() + 1, content, userId);
        f.getVersions().add(v);
        return v.version();
    }

    private void charge(User user, long nbytes) {
        if (user.getUsedBytes() + nbytes >= user.getQuotaBytes()) {
            throw new QuotaExceededException(user.getUserId() + ": " + user.getUsedBytes()
                    + "+" + nbytes + " > " + user.getQuotaBytes());
        }
        user.setUsedBytes(user.getUsedBytes() + nbytes);
    }

    // ------------------------------------------------------------------- read
    public byte[] download(String userId, long fileId) {
        return requireFile(fileId, userId, Role.VIEWER).current().content();
    }

    public byte[] download(String userId, long fileId, int version) {
        BoxFile f = requireFile(fileId, userId, Role.VIEWER);
        for (FileVersion v : f.getVersions()) {
            if (v.version() == version) return v.content();
        }
        throw new NotFoundException("version " + version + " of file " + fileId);
    }

    public List<String> listFolder(String userId, long folderId) {
        Folder folder = requireFolder(folderId, userId, Role.VIEWER);
        List<String> names = new ArrayList<>(folder.getChildren().keySet());
        names.sort(null);
        return names;
    }

    // ----------------------------------------------------------------- delete
    public void delete(String userId, long itemId) {
        Item item = require(itemId, userId, Role.EDITOR);
        if (item.getParentId() == null) {
            throw new ConflictException("cannot delete a root folder");
        }
        Folder parent = (Folder) get(item.getParentId());
        parent.getChildren().remove(item.getName());
        deleteRecursive(item);
    }

    private void deleteRecursive(Item item) {
        if (item instanceof Folder folder) {
            for (Long childId : new ArrayList<>(folder.getChildren().values())) {
                deleteRecursive(items.get(childId));
            }
        }
        items.remove(item.getItemId());
    }

    // ---------------------------------------------------------------- sharing
    /** Grant targetUser a role on an item. Only owners can share. */
    public void share(String userId, long itemId, String targetUser, Role role) {
        require(itemId, userId, Role.OWNER);
        if (!users.containsKey(targetUser)) throw new NotFoundException("user " + targetUser);
        if (role == Role.OWNER) throw new IllegalArgumentException("cannot grant OWNER");
        grants.put(new Grant(itemId, targetUser), role);
    }

    // ----------------------------------------------------------------- search
    /**
     * Return ids of files the user can view whose name contains query
     * (case-insensitive), sorted by id.
     */
    public List<Long> search(String userId, String query) {
        String q = query.toLowerCase();
        List<Long> results = new ArrayList<>();
        for (Map.Entry<Long, Item> e : items.entrySet()) {
            Item item = e.getValue();
            if (item instanceof BoxFile && item.getName().toLowerCase().contains(q)
                    && perms.can(e.getKey(), userId, Role.VIEWER)) {
                results.add(e.getKey());
            }
        }
        results.sort(null);
        return results;
    }
}
