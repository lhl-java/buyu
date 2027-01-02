mergeInto(LibraryManager.library, {
    BuyuFeatureState: function (begin) {
        return globalThis.buyuFeatureState ? globalThis.buyuFeatureState(begin) : 1;
    }
});
