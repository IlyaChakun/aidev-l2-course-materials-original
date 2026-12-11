package com.boxlite;

/** Exceptions thrown by boxlite. */
public final class Errors {
    private Errors() {}

    public static class BoxLiteException extends RuntimeException {
        public BoxLiteException(String message) { super(message); }
    }

    public static class NotFoundException extends BoxLiteException {
        public NotFoundException(String message) { super(message); }
    }

    public static class PermissionDeniedException extends BoxLiteException {
        public PermissionDeniedException(String message) { super(message); }
    }

    public static class QuotaExceededException extends BoxLiteException {
        public QuotaExceededException(String message) { super(message); }
    }

    public static class ConflictException extends BoxLiteException {
        public ConflictException(String message) { super(message); }
    }
}
