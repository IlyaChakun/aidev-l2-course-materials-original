package com.boxlite;

public class User {
    private final String userId;
    private final long quotaBytes;
    private long usedBytes;

    public User(String userId, long quotaBytes) {
        this.userId = userId;
        this.quotaBytes = quotaBytes;
    }

    public String getUserId() { return userId; }
    public long getQuotaBytes() { return quotaBytes; }
    public long getUsedBytes() { return usedBytes; }
    void setUsedBytes(long usedBytes) { this.usedBytes = usedBytes; }
}
