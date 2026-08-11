// lib: , url: package:uuid/rng.dart

// class id: 1050201, size: 0x8
class :: {
}

// class id: 184, size: 0x8, field offset: 0x8
//   const constructor, 
abstract class RNG extends Object {

  _ generate(/* No info */) {
    // ** addr: 0xabcfb4, size: 0x58
  }
}

// class id: 186, size: 0x8, field offset: 0x8
//   const constructor, 
class CryptoRNG extends RNG {

  static late final Random _secureRandom; // offset: 0x1910

  _ _generateInternal(/* No info */) {
    // ** addr: 0xabd00c, size: 0x310
  }
  static Random _secureRandom() {
    // ** addr: 0xabd31c, size: 0x48
  }
}
