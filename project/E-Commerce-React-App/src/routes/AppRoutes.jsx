import { Routes, Route } from "react-router-dom";
import ProtectedRoute from "./ProtectedRoute";
import Wishlist from "../pages/Wishlist";
import VerifyEmail from "../pages/VerifyEmail";
import Home from "../pages/Home";
import Products from "../pages/Products";
import ProductDetails from "../pages/ProductDetails";
import AddProduct from "../pages/AddProduct";
import EditProduct from "../pages/EditProduct";
import Register from "../pages/Register";
import Login from "../pages/Login";
import Logout from "../pages/Logout";
function AppRoutes({ user, setUser, onLogout }) {
 return (
   <Routes>
     <Route
       path="/"
       element={<Home />}
     />

     <Route
       path="/products"
       element={<Products user={user} />}
     />

     <Route
       path="/products/:id"
       element={<ProductDetails />}
     />
     <Route
 path="/add-product"
 element={<ProtectedRoute user={user}><AddProduct /></ProtectedRoute>}
/>
<Route
 path="/edit-product/:id"
 element={<ProtectedRoute user={user}><EditProduct /></ProtectedRoute>}
/>
<Route
  path="/register"
  element={<Register />}
/>

<Route path="/login" element={<Login setUser={setUser} />} />
<Route path="/verify-email" element={<VerifyEmail />} />
<Route
  path="/logout"
  element={<Logout onLogout={onLogout} />}
/>


<Route
  path="/wishlist"
  element={<Wishlist />}
/>

   </Routes>
 );
}

export default AppRoutes;
