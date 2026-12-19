import { useEffect, useState } from "react";
import api from "../services/api";
import ProductCard from "../components/ProductCard";
import { Link } from "react-router-dom";
function Products({ user }) {
  const [search, setSearch] = useState("");
 const [products, setProducts] =
   useState([]);
   const [budget, setBudget] =
  useState("All");
const [category, setCategory] =
  useState("All");
  const [sort, setSort] =
  useState("");

 useEffect(() => {
   async function getProducts() {
     try {
       const response = await api.get("/products");
       setProducts(response.data);
     } catch (error) {
       console.log(error);
     }
   }

   getProducts();
 }, []);
async function deleteProduct(id) {
  try {
    await api.delete(`/products/${id}`);
    setProducts((prev) => prev.filter((product) => product.id !== id));
  } catch (error) {
    const detail = error.response?.data?.detail;
    alert(typeof detail === "string" ? detail : "Could not delete product.");
  }
}

const filteredProducts =
  products.filter(
    product => {

      const searchMatch =
        (product.name ?? "")
          .toLowerCase()
          .includes(
            search.toLowerCase()
          );

      const categoryMatch =
        category === "All" ||
        product.category ===
          category;
const budgetMatch =
  budget === "All" ||
  product.budget === budget;

      return (
        searchMatch &&
        categoryMatch  && budgetMatch
      );
    }
  );
let finalProducts =
  [...filteredProducts];

if (sort === "high") {

  finalProducts.sort(
    (a, b) =>
      b.rating - a.rating
  );

}

if (sort === "low") {

  finalProducts.sort(
    (a, b) =>
      a.rating - b.rating
  );}
 return (
   <>
     <h1>Popular Products</h1>
     {user && (
       <Link to="/add-product" className="view-btn">
         Add Product
       </Link>
     )}
<div className="filters">

  <input
    type="text"
    placeholder="Search Product"
    value={search}
    onChange={(e)=>
      setSearch(e.target.value)
    }
  />

  <select
    value={category}
    onChange={(e)=>
      setCategory(e.target.value)
    }
  >
    <option>All</option>
    <option>Electronics</option>
    <option>Fashion</option>
    <option>Footwear</option>
    <option>Accessories</option>
  </select>

  <select
    value={budget}
    onChange={(e)=>
      setBudget(e.target.value)
    }
  >
    <option>All</option>
    <option>Low</option>
    <option>Medium</option>
    <option>High</option>
  </select>

  <select
    value={sort}
    onChange={(e)=>
      setSort(e.target.value)
    }
  >
    <option value="">
      Sort Rating
    </option>

    <option value="high">
      High To Low
    </option>

    <option value="low">
      Low To High
    </option>
  </select>

</div>

     <div className="products">
       {finalProducts.map((product) => (
         <ProductCard
           key={product.id}
           product={product}
           user={user}
           onDelete={deleteProduct}
         />
       ))}
     </div>
   </>
 );
}

export default Products;
