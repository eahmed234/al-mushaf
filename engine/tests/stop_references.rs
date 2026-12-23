//! The stop forms the web's tests of the drawn signs read are the engine's (`examples/stop_references.rs` writes the
//! files).
#[path = "../examples/stop_references.rs"]
mod made;

#[test]
fn the_files_are_the_engines() {
    let m = made::engine();
    for (file, text) in made::files().iter().zip(made::references(&m)) {
        // (not the texts: they are long)
        assert!(std::fs::read_to_string(file).unwrap() == text, "{}: cargo run --release --example stop_references", file.display());
    }
}
