package com.boxlite;

/** Key for a sharing grant: a user on an item. */
public record Grant(long itemId, String userId) {}
