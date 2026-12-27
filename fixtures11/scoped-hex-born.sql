USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(50) COLLATE utf8mb4_general_ci, `born` date, `phone` bigint, `note` varchar(200), `city` varchar(50)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'Alice Example','1990-05-17',81234567890,X'626f726e20313939302d30352d3137206f6b','Rosemont');
